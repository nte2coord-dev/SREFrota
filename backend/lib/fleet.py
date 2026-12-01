"""Shared fleet helpers: protocol numbers, seat math, deadlines, doc normalisation, notifications."""

import os
import re
import unicodedata
from datetime import datetime, time, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

from pymongo import ReturnDocument

from lib.dates import today_iso
from lib.db import db
from lib.emailer import EMAIL_FROM_NAME, fmt_date, render, send_email

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "")
TZ = ZoneInfo(os.environ.get("APP_TZ", "America/Sao_Paulo"))
CANCEL_HOUR = 16  # cancelamento até 16h do dia anterior à saída


def clean(doc: dict | None) -> dict | None:
    if not doc:
        return doc
    doc.pop("_id", None)
    for k in ("created_at", "decided_at"):
        v = doc.get(k)
        if isinstance(v, datetime) and v.tzinfo is None:
            doc[k] = v.replace(tzinfo=timezone.utc)
    return doc


async def next_protocol(prefix: str) -> str:
    year = today_iso()[:4]
    key = f"{prefix}-{year}"
    res = await db.counters.find_one_and_update(
        {"_id": key}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER
    )
    return f"{key}-{res['seq']:04d}"


# ---------- Datas ----------
def departure_dt(trip: dict) -> datetime:
    d = datetime.strptime(f"{trip['data_saida']} {trip['hora_saida']}", "%Y-%m-%d %H:%M")
    return d.replace(tzinfo=TZ)


def cancel_deadline(trip: dict) -> datetime:
    day = datetime.strptime(trip["data_saida"], "%Y-%m-%d").date() - timedelta(days=1)
    return datetime.combine(day, time(CANCEL_HOUR, 0), tzinfo=TZ)


def can_cancel(trip: dict) -> bool:
    return datetime.now(TZ) <= cancel_deadline(trip)


# ---------- Vagas ----------
async def approved_caronas(trip_id: str) -> int:
    return await db.caronas.count_documents({"trip_id": trip_id, "status": "deferida"})


async def seats_left(trip: dict, vehicle: dict | None = None) -> int | None:
    if not trip.get("vehicle_id"):
        return None
    vehicle = vehicle or await db.vehicles.find_one({"id": trip["vehicle_id"]})
    if not vehicle:
        return None
    left = vehicle["vagas"] - 1 - trip.get("passageiros", 1) - await approved_caronas(trip["id"])
    return max(left, 0)


async def reserve_unobserved_caronas(trip: dict) -> list[dict]:
    if trip.get("status") != "deferida":
        return []

    pending = await db.caronas.find(
        {"trip_id": trip["id"], "status": "pendente"}, {"_id": 0}
    ).sort("created_at", 1).to_list(200)
    reserved = []
    for carona in pending:
        if str(carona.get("motivo") or "").strip():
            continue
        if (await seats_left(trip) or 0) <= 0:
            break
        decided_at = datetime.now(timezone.utc)
        result = await db.caronas.update_one(
            {"id": carona["id"], "status": "pendente"},
            {"$set": {"status": "deferida", "decided_at": decided_at}},
        )
        if result.modified_count:
            carona.update(status="deferida", decided_at=decided_at)
            reserved.append(clean(carona))
    return reserved


def destino_label(trip: dict) -> str:
    return " → ".join(f"{d['local']} ({d['municipio']})" for d in trip.get("destinos", []))


# ---------- Notificações (templates server-side) ----------
def _when(trip: dict) -> str:
    return f"{fmt_date(trip['data_saida'])} às {trip['hora_saida']}"


async def notify_trip_received(trip: dict) -> None:
    html = render(
        f"Nova solicitação {trip['protocolo']}", "Administrador(a)",
        [("Protocolo", trip["protocolo"]), ("Solicitante", trip["solicitante_nome"]),
         ("Diretoria / Setor", f"{trip['diretoria']} — {trip.get('setor', '')}"),
         ("Celular / Ramal", f"{trip.get('solicitante_celular', '')} / {trip.get('ramal', '') or '—'}"),
         ("Tipo", trip["tipo"]), ("Passageiros", str(trip.get("passageiros", 1))),
         ("É necessário motorista?", "SIM" if trip.get("motorista_necessario", True) else "NÃO"),
         ("Saída", _when(trip)), ("Destino", destino_label(trip)),
         *([("Condutor credenciado informado", trip["condutor_nome"])]
           if not trip.get("motorista_necessario", True) and trip.get("condutor_nome") else []),
         *([("Servidor/local de encontro", trip["servidor_local_embarque"])]
           if trip.get("servidor_local_embarque") else []),
         *([("Observações", trip["observacoes"])] if trip.get("observacoes") else []),
         *[(f"Servidor acompanhante {index + 1}", f"{server['nome']} — {server['setor']} — {server['celular']} — {server['email']}")
           for index, server in enumerate(trip.get("servidores", []))]],
        "Uma nova solicitação de saída foi registrada e aguarda análise no painel administrativo.",
    )
    await send_email(to=ADMIN_EMAIL, subject=f"[{trip['tipo']}] Nova solicitação {trip['protocolo']}", html=html)


async def notify_trip_decision(trip: dict, vehicle: dict | None, driver: dict | None) -> None:
    deferida = trip["status"] == "deferida"
    lines = [("Protocolo", trip["protocolo"]), ("Situação", "DEFERIDA" if deferida else "INDEFERIDA"),
             ("Saída da SRE", _when(trip)), ("Retorno previsto", trip["hora_retorno"]),
             ("Destino", destino_label(trip))]
    lines.append(("É necessário motorista?", "SIM" if trip.get("motorista_necessario", True) else "NÃO"))
    if not trip.get("motorista_necessario", True):
        lines.append(("Condutor credenciado", trip.get("condutor_nome", "")))
    if trip.get("servidor_local_embarque"):
        lines.append(("Servidor/local de encontro", trip["servidor_local_embarque"]))
    if trip.get("observacoes"):
        lines.append(("Observações do solicitante", trip["observacoes"]))
    if deferida and vehicle:
        lines.append(("Veículo", f"{vehicle['modelo']} — {vehicle['placa']}"))
    if deferida and driver:
        lines.append(("Motorista", driver["nome"]))
    if trip.get("admin_obs"):
        lines.append(("Observação", trip["admin_obs"]))
    if deferida:
        lines.append(("Cancelamento", f"até {cancel_deadline(trip).strftime('%d/%m/%Y às %H:%M')}"))
    msg = ("Sua solicitação de saída foi deferida. Compareça no horário indicado."
           if deferida else "Sua solicitação de saída foi indeferida. Veja a observação abaixo.")
    html = render(f"Solicitação {trip['protocolo']} {'deferida' if deferida else 'indeferida'}",
                  trip["solicitante_nome"], lines, msg)
    await send_email(to=trip["solicitante_email"],
                     subject=f"Solicitação {trip['protocolo']}: {'deferida' if deferida else 'indeferida'}", html=html)


async def notify_carona_received(carona: dict, trip: dict) -> None:
    auto_reserved = carona["status"] == "deferida"
    html = render(
        f"Novo pedido de carona {carona['protocolo']}", "Administrador(a)",
        [("Protocolo", carona["protocolo"]), ("Nome", carona["nome"]),
         ("Setor", carona.get("setor", "")),
         ("Celular", carona.get("celular", "")), ("E-mail", carona["email"]),
         ("Viagem", trip["protocolo"]), ("Saída", _when(trip))],
        "A vaga foi reservada automaticamente." if auto_reserved
        else "Um novo pedido de carona aguarda análise no painel administrativo.",
    )
    subject = "Carona reservada" if auto_reserved else "Novo pedido de carona"
    await send_email(to=ADMIN_EMAIL, subject=f"{subject} {carona['protocolo']}", html=html)


async def notify_carona_decision(carona: dict, trip: dict) -> None:
    deferida = carona["status"] == "deferida"
    lines = [("Protocolo", carona["protocolo"]), ("Setor", carona.get("setor", "")),
             ("Situação", "DEFERIDA" if deferida else "INDEFERIDA"),
             ("Viagem", trip["protocolo"]), ("Saída da SRE", _when(trip)),
             ("Retorno previsto", trip["hora_retorno"]), ("Destino", destino_label(trip))]
    if carona.get("admin_obs"):
        lines.append(("Observação", carona["admin_obs"]))
    if deferida:
        lines.append(("Cancelamento", f"até {cancel_deadline(trip).strftime('%d/%m/%Y às %H:%M')}"))
    msg = ("Seu pedido de carona foi deferido. Compareça à SRE no horário de saída."
           if deferida else "Seu pedido de carona foi indeferido.")
    html = render(f"Carona {carona['protocolo']} {'deferida' if deferida else 'indeferida'}",
                  carona["nome"], lines, msg)
    await send_email(to=carona["email"],
                     subject=f"Pedido de carona {carona['protocolo']}: {'deferido' if deferida else 'indeferido'}", html=html)


async def notify_cancelled(kind: str, protocolo: str, nome: str, trip: dict) -> None:
    html = render(
        f"{kind} {protocolo} cancelada", "Administrador(a)",
        [("Protocolo", protocolo), ("Solicitante", nome), ("Viagem", trip["protocolo"]), ("Saída", _when(trip))],
        f"O solicitante cancelou o pedido ({kind.lower()}).",
    )
    await send_email(to=ADMIN_EMAIL, subject=f"{kind} {protocolo} cancelada pelo solicitante", html=html)


async def cancel_trip_caronas(trip: dict) -> list[dict]:
    """Cancela (soft) as caronas ativas da viagem e devolve as afetadas — chamado antes da resposta."""
    q = {"trip_id": trip["id"], "status": {"$in": ["pendente", "deferida"]}}
    caronas = await db.caronas.find(q, {"_id": 0}).to_list(100)
    await db.caronas.update_many(q, {"$set": {"status": "cancelada"}})
    return caronas


async def notify_trip_cancelled_to_riders(trip: dict, caronas: list[dict]) -> None:
    """Viagem cancelada → avisa caronas afetadas e motorista."""
    for c in caronas:
        html = render(f"Viagem {trip['protocolo']} cancelada", c["nome"],
                      [("Sua carona", c["protocolo"]), ("Saída prevista", _when(trip)), ("Destino", destino_label(trip))],
                      "A viagem na qual você pediu carona foi cancelada. Sua carona também foi cancelada.")
        await send_email(to=c["email"], subject=f"Viagem {trip['protocolo']} cancelada", html=html)
    driver = await db.drivers.find_one({"id": trip.get("driver_id")}) if trip.get("driver_id") else None
    if driver and driver.get("email"):
        html = render(f"Viagem {trip['protocolo']} cancelada", driver["nome"],
                      [("Protocolo", trip["protocolo"]), ("Saída prevista", _when(trip)), ("Destino", destino_label(trip))],
                      "Esta viagem foi cancelada. Desconsidere a guia do motorista enviada anteriormente.")
        await send_email(to=driver["email"], subject=f"Viagem {trip['protocolo']} cancelada", html=html)


def _td(v: str, bold: bool = False) -> str:
    w = "font-weight:600;" if bold else ""
    return f'<td style="border:1px solid #0f172a;padding:6px;font-size:13px;color:#0f172a;{w}">{escape(v)}</td>'


def setor_guia_tipo(setor: str | None) -> str | None:
    normalized = unicodedata.normalize("NFKD", setor or "")
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    normalized = re.sub(r"[\W_]+", "", normalized.casefold())
    if normalized == "nte":
        return "nte"
    if normalized in {"pcontas", "prestacaodecontas"}:
        return "pcontas"
    return "setor" if normalized else None


def is_nte(trip: dict) -> bool:
    return setor_guia_tipo(trip.get("setor")) == "nte"


def has_sector_guide(trip: dict) -> bool:
    return setor_guia_tipo(trip.get("setor")) is not None


async def _guide_html(trip: dict, title: str, greeting: str, nte: bool = False) -> str:
    vehicle = await db.vehicles.find_one({"id": trip.get("vehicle_id")}) if trip.get("vehicle_id") else None
    driver = await db.drivers.find_one({"id": trip.get("driver_id")}) if trip.get("driver_id") else None
    caronas = await db.caronas.find({"trip_id": trip["id"], "status": "deferida"}).to_list(100)
    vehicle, driver = vehicle or {}, driver or {}
    table = 'style="border-collapse:collapse;width:100%;margin-top:8px"'

    def h3(t: str) -> str:
        return f'<h3 style="margin:18px 0 0;font-size:14px;color:#0f172a">{escape(t)}</h3>'

    def rows(items: list[tuple[str, str]]) -> str:
        return f'<table {table}>' + "".join(f"<tr>{_td(k)}{_td(v or '—', True)}</tr>" for k, v in items) + "</table>"

    body = ""
    if nte:
        body += h3("Dados do solicitante") + rows([
            ("Nome", trip["solicitante_nome"]), ("E-mail", trip["solicitante_email"]),
            ("Diretoria / Setor", f"{trip['diretoria']} / {trip.get('setor', '')}"),
            ("Celular / Ramal", f"{trip.get('solicitante_celular', '')} / {trip.get('ramal', '') or '—'}"),
            ("Tipo", trip["tipo"]), ("Passageiros", str(trip.get("passageiros", 1))),
            ("É necessário motorista?", "SIM" if trip.get("motorista_necessario", True) else "NÃO"),
            *([("Condutor credenciado", trip["condutor_nome"])]
              if not trip.get("motorista_necessario", True) and trip.get("condutor_nome") else [])])
    body += h3("Serviço externo — datas, horários e roteiro") + rows([
        ("Protocolo", trip["protocolo"]), ("Data do serviço externo", fmt_date(trip["data_servico"])),
        ("Data de saída da SRE", fmt_date(trip["data_saida"])), ("Hora de saída da SRE", trip["hora_saida"]),
        ("Hora de retorno à SRE", trip["hora_retorno"]), ("Roteiro", trip["roteiro"]),
        ("Motorista aguarda no local", "SIM" if trip.get("motorista_aguarda") else "NÃO")])
    body += h3("Motorista e veículo") + rows([
        ("Motorista", driver.get("nome") or (
            trip.get("condutor_nome") if not trip.get("motorista_necessario", True)
            else "A definir pela administração"
        )),
        ("Telefone", driver.get("telefone", "")),
        ("Veículo", f"{vehicle['modelo']} — {vehicle['placa']}" if vehicle else "A definir pela administração")])
    if trip.get("servidor_local_embarque"):
        body += h3("Servidor que embarcará fora da SRE") + rows([
            ("Servidor/local de encontro", trip["servidor_local_embarque"])])
    route_rows = (
        f"<tr>{_td('Nº', True)}{_td('Município', True)}{_td('Local do evento', True)}"
        f"{_td('Endereço', True)}{_td('E-mail da escola', True)}</tr>"
        f"<tr>{_td('00')}{_td('SRE (saída)')}{_td(trip['hora_saida'])}{_td('')}{_td('')}</tr>"
    )
    for i, d in enumerate(trip["destinos"], 1):
        route_rows += (
            f"<tr>{_td(f'{i:02d}')}{_td(d['municipio'])}{_td(d['local'])}"
            f"{_td(d['endereco'])}{_td(d.get('email') or '—')}</tr>"
        )
    if trip["roteiro"] != "Somente ida":
        route_rows += f"<tr>{_td('↩')}{_td('SRE (retorno)')}{_td(trip['hora_retorno'])}{_td('')}{_td('')}</tr>"
    body += h3("Destino — município, local do evento, endereço e e-mail") + f'<table {table}>{route_rows}</table>'
    body += h3("Objetivo") + rows([("Objetivo", trip["objetivo"])])
    if trip.get("observacoes"):
        body += h3("Observações do solicitante") + rows([("Observações", trip["observacoes"])])
    if setor_guia_tipo(trip.get("setor")) == "pcontas":
        body += (
            h3("Confirmação da visita — Prestação de Contas")
            + '<p style="font-size:13px;color:#0f172a">Após a realização da visita, a assinatura do diretor da escola confirma que a atividade descrita nesta guia ocorreu no local indicado.</p>'
            + '<p style="font-size:13px;color:#0f172a">Data da visita: ____/____/________ &nbsp; Horário: ______:______</p>'
        )
    pax = [(f"{trip['solicitante_nome']} (solicitante)", trip.get("solicitante_celular", ""),
            f"{trip['diretoria']} {('— ' + trip['setor']) if trip.get('setor') else ''}")]
    pax += [
        (f"{server['nome']} (servidor acompanhante)", f"{server['celular']} · {server['email']}", server["setor"])
        for server in trip.get("servidores", [])
    ]
    pax += [(f"{c['nome']} (carona {c['protocolo']})", c.get("celular", ""), c.get("diretoria", "")) for c in caronas]
    body += h3("Passageiros") + f'<table {table}>' + "".join(f"<tr>{_td(a, True)}{_td(b)}{_td(c)}</tr>" for a, b, c in pax) + "</table>"
    if trip.get("admin_obs"):
        body += f'<p style="margin-top:14px;font-size:13px;color:#334155"><b>Observação:</b> {escape(trip["admin_obs"])}</p>'
    return (
        '<table role="presentation" width="100%" style="background:#f8fafc"><tr><td style="padding:24px">'
        '<table role="presentation" width="100%" style="max-width:640px;margin:0 auto;background:#ffffff;'
        'border:1px solid #e2e8f0;border-radius:12px"><tr><td style="padding:24px;font-family:Arial,sans-serif">'
        f'<p style="margin:0;font-size:12px;letter-spacing:1px;color:#1e3a8a;font-weight:700">{escape(EMAIL_FROM_NAME.upper())}</p>'
        f'<h2 style="margin:4px 0 4px;color:#0f172a">{escape(title)}</h2>'
        f'<p style="color:#334155;font-size:14px">{escape(greeting)}</p>'
        + body
        + f'<p style="margin-top:24px;font-size:12px;color:#94a3b8">Mensagem automática enviada por {escape(EMAIL_FROM_NAME)}.</p>'
        '</td></tr></table></td></tr></table>'
    )


async def send_sector_guide(trip_id: str, motivo: str = "Sua solicitação foi registrada") -> None:
    """Send the special-sector visit guide to the applicant and administration."""
    trip = await db.trips.find_one({"id": trip_id})
    guide_type = setor_guia_tipo(trip.get("setor")) if trip else None
    if not trip or guide_type is None:
        return
    if guide_type == "nte":
        title = f"Guia NTE — {trip['protocolo']}"
    elif guide_type == "pcontas":
        title = f"Confirmação de visita — Prestação de Contas — {trip['protocolo']}"
    else:
        title = f"Guia de visita — {trip.get('setor', 'Setor')} — {trip['protocolo']}"
    html = await _guide_html(trip, title, f"Olá, {trip['solicitante_nome']}. {motivo}. Segue a guia completa da solicitação.", nte=True)
    subject = f"{title} ({fmt_date(trip['data_saida'])} {trip['hora_saida']})"
    await send_email(to=trip["solicitante_email"], subject=subject, html=html)
    await send_email(to=ADMIN_EMAIL, subject=subject, html=html)


async def send_nte_guide(trip_id: str, motivo: str = "Sua solicitação foi registrada") -> None:
    """Backward-compatible wrapper for existing NTE guide callers."""
    trip = await db.trips.find_one({"id": trip_id})
    if trip and is_nte(trip):
        await send_sector_guide(trip_id, motivo)


async def send_driver_guide(trip_id: str, motivo: str = "Guia emitida", include_sector_guide: bool = True) -> None:
    """E-mail com a Guia do Motorista completa (deferimento, alteração, nova carona)."""
    trip = await db.trips.find_one({"id": trip_id})
    if not trip or trip.get("status") != "deferida":
        return
    if include_sector_guide and has_sector_guide(trip):
        await send_sector_guide(trip_id, motivo)
    if trip.get("driver_id"):
        driver = await db.drivers.find_one({"id": trip["driver_id"]})
        if not driver or not driver.get("email"):
            return
        recipient = driver["email"]
        greeting_name = driver["nome"]
    else:
        recipient = trip["solicitante_email"]
        greeting_name = trip["solicitante_nome"]
    html = await _guide_html(trip, f"Guia do Motorista — {trip['protocolo']}",
                             f"Olá, {greeting_name}. {motivo}. Confira o trajeto, horários e passageiros.")
    await send_email(to=recipient, subject=f"Guia do Motorista — {trip['protocolo']} ({fmt_date(trip['data_saida'])} {trip['hora_saida']})", html=html)


async def send_departure_alerts() -> int:
    """Alerta de saída para viagens deferidas que partem nos próximos 30 min (cron a cada 15 min)."""
    now = datetime.now(TZ)
    today = now.strftime("%Y-%m-%d")
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    trips = await db.trips.find({"status": "deferida", "alerta_enviado": {"$ne": True},
                                 "data_saida": {"$in": [today, tomorrow]}}).to_list(500)
    sent = 0
    for t in trips:
        dep = departure_dt(t)
        if not (now <= dep <= now + timedelta(minutes=30)):
            continue
        claimed = await db.trips.update_one({"id": t["id"], "alerta_enviado": {"$ne": True}},
                                            {"$set": {"alerta_enviado": True}})
        if not claimed.modified_count:
            continue
        vehicle = await db.vehicles.find_one({"id": t.get("vehicle_id")}) or {}
        driver = await db.drivers.find_one({"id": t.get("driver_id")}) or {}
        caronas = await db.caronas.find({"trip_id": t["id"], "status": "deferida"}).to_list(100)
        lines = [("Protocolo", t["protocolo"]), ("Saída da SRE", _when(t)),
                 ("Veículo", f"{vehicle.get('modelo', '')} — {vehicle.get('placa', '')}"),
                 ("Motorista", driver.get("nome") or t.get("condutor_nome", "")),
                 ("Destino", destino_label(t))]
        if t.get("servidor_local_embarque"):
            lines.append(("Servidor/local de encontro", t["servidor_local_embarque"]))
        people = [(t["solicitante_nome"], t["solicitante_email"])]
        people += [(c["nome"], c["email"]) for c in caronas]
        if driver.get("email"):
            people.append((driver["nome"], driver["email"]))
        for name, email in people:
            html = render(f"Saída em breve — {t['protocolo']}", name, lines,
                          f"Lembrete: o veículo sai da SRE às {t['hora_saida']}. Esteja no local de embarque com antecedência.")
            await send_email(to=email, subject=f"Lembrete: saída às {t['hora_saida']} — {t['protocolo']}", html=html)
        sent += 1
    return sent
