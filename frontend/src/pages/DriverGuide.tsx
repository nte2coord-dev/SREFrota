import { Navigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { apiGet, ApiError } from "@/lib/api";
import type { DriverGuide } from "@/lib/types";
import { fmtDate, fmtDateTime } from "@/lib/format";
import { Button } from "@/components/ui/button";

function Cell({ label, value, testId }: { label: string; value: string; testId?: string }) {
  return (
    <div className="border border-black p-2">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-600">{label}</p>
      <p className="text-sm font-semibold text-black" data-testid={testId}>{value || "—"}</p>
    </div>
  );
}

function H2({ children }: { children: React.ReactNode }) {
  return <h2 className="mb-2 text-sm font-bold uppercase tracking-wider">{children}</h2>;
}

/** Folha imprimível compartilhada para motorista, NTE e confirmação de visita de Prestação de Contas. */
export function GuideSheet({ g, loading, error, nte = false, pcontas = false, specialGuide = false, protocolo, destinoIndex, showPrintButton = true }: {
  g?: DriverGuide; loading: boolean; error: string | null; nte?: boolean; pcontas?: boolean; specialGuide?: boolean; protocolo?: string;
  destinoIndex?: number; showPrintButton?: boolean;
}) {
  const t = g?.trip;
  const setorEspecial = nte || pcontas || specialGuide;
  const pending = "A definir pela administração";
  const destinos = t && destinoIndex !== undefined
    ? t.destinos.map((destino, index) => ({ destino, index })).filter(({ index }) => index === destinoIndex)
    : t?.destinos.map((destino, index) => ({ destino, index })) ?? [];
  return (
    <div className="min-h-screen bg-slate-100 py-8 print:bg-white print:py-0">
      {showPrintButton && (
        <div className="no-print mx-auto mb-4 flex max-w-[210mm] justify-end px-4">
          <Button onClick={() => window.print()} disabled={!g} data-testid="guide-print-btn"><Printer className="size-4" /> Imprimir / Salvar PDF</Button>
        </div>
      )}
      <div
        className={`print-sheet mx-auto max-w-[210mm] bg-white p-10 text-black shadow-lg${setorEspecial && destinoIndex !== undefined && destinoIndex < (t?.destinos.length ?? 0) - 1 ? " print-page-break" : ""}`}
        data-testid={pcontas
          ? (destinoIndex === undefined || destinoIndex === 0 ? "pcontas-guide-sheet" : `pcontas-guide-sheet-${destinoIndex + 1}`)
          : nte
            ? (destinoIndex === undefined || destinoIndex === 0 ? "nte-guide-sheet" : `nte-guide-sheet-${destinoIndex + 1}`)
            : specialGuide ? "sector-guide-sheet" : "driver-guide-sheet"}
      >
        <header className="flex items-start justify-between border-b-2 border-black pb-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest">Governo do Estado de Minas Gerais</p>
            <p className="text-xs uppercase tracking-widest">Secretaria de Estado de Educação · SRE - Metropolitana A</p>
            <h1 className="mt-3 text-2xl font-bold">
              {setorEspecial
                ? `${pcontas ? "Guia de visita — Prestação de Contas" : nte ? "Guia NTE — Serviço Externo" : "Guia de visita — Serviço Externo"}${destinoIndex !== undefined ? ` · Destino ${String(destinoIndex + 1).padStart(2, "0")}` : ""}`
                : "Guia do Motorista — Roteiro de Viagem"}
            </h1>
          </div>
          <div className="text-right">
            <p className="text-[10px] uppercase tracking-widest">Protocolo</p>
            <p className="font-mono text-xl font-bold" data-testid="guide-protocol">{t?.protocolo ?? protocolo ?? "—"}</p>
            {t && <p className="mt-1 text-xs font-semibold uppercase">{t.tipo}{setorEspecial ? ` · ${t.status}` : ""}</p>}
          </div>
        </header>

        {loading && <p className="py-10 text-center">Carregando guia...</p>}
        {error && <p className="py-10 text-center" data-testid="guide-error">{error}</p>}

        {g && t && (
          <>
            {setorEspecial && (
              <section className="mt-5" data-testid={pcontas ? "pcontas-solicitante-section" : "nte-solicitante-section"}>
                <H2>Dados do solicitante</H2>
                <div className="grid grid-cols-2">
                  <Cell label="Nome" value={t.solicitante_nome} testId={pcontas ? "pcontas-solicitante-nome" : "nte-solicitante-nome"} />
                  <Cell label="E-mail" value={t.solicitante_email} />
                  <Cell label="Diretoria" value={t.diretoria} />
                  <Cell label="Setor" value={t.setor} testId={pcontas ? "pcontas-solicitante-setor" : "nte-solicitante-setor"} />
                  <Cell label="Celular" value={t.solicitante_celular} />
                  <Cell label="Ramal" value={t.ramal} />
                  <Cell label="Tipo de solicitação" value={t.tipo} />
                  <Cell label="Nº de passageiros" value={String(t.passageiros)} />
                </div>
              </section>
            )}

            <section className="mt-5">
              {setorEspecial && <H2>Serviço externo — datas, horários e roteiro</H2>}
              <div className="grid grid-cols-2">
                <Cell
                  label="Motorista"
                  value={g.driver?.nome ?? (!t.motorista_necessario ? t.condutor_nome : setorEspecial ? pending : "")}
                  testId="guide-driver"
                />
                <Cell label="Telefone / CNH" value={[g.driver?.telefone, g.driver?.cnh].filter(Boolean).join(" · ")} />
                <Cell label="Veículo" value={g.vehicle ? `${g.vehicle.modelo} — ${g.vehicle.placa}` : setorEspecial ? pending : ""} testId="guide-vehicle" />
                <Cell label="É necessário motorista?" value={t.motorista_necessario ? "SIM" : "NÃO"} testId="guide-motorista-necessario" />
                {!t.motorista_necessario && <Cell label="Condutor credenciado" value={t.condutor_nome} testId="guide-condutor-nome" />}
                {t.servidor_local_embarque && (
                  <Cell label="Servidor/local de encontro" value={t.servidor_local_embarque} testId="guide-servidor-local-embarque" />
                )}
                <Cell label="Roteiro" value={t.roteiro} />
                <Cell label="Data de saída da SRE" value={fmtDate(t.data_saida)} />
                <Cell label="Data do serviço externo" value={fmtDate(t.data_servico)} />
                <Cell label="Hora de saída da SRE" value={t.hora_saida} testId="guide-hora-saida" />
                <Cell label="Hora de retorno à SRE" value={t.hora_retorno} testId="guide-hora-retorno" />
                <Cell label="Aguardar no local?" value={t.motorista_aguarda ? "SIM — aguardar o solicitante" : "NÃO"} />
                {!setorEspecial && <Cell label="Solicitante / Diretoria" value={`${t.solicitante_nome} — ${t.diretoria}${t.setor ? ` / ${t.setor}` : ""}`} />}
                {!setorEspecial && <Cell label="Contato do solicitante" value={[t.solicitante_celular, t.ramal && `ramal ${t.ramal}`].filter(Boolean).join(" · ")} testId="guide-solicitante-contato" />}
              </div>
            </section>

            <section className="mt-6">
              <H2>{setorEspecial ? "Destino — local do evento e endereço" : "Trajeto"}</H2>
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="bg-slate-100">
                    <th className="border border-black p-2 text-left">Nº</th>
                    <th className="border border-black p-2 text-left">Município</th>
                    <th className="border border-black p-2 text-left">Local do evento</th>
                    <th className="border border-black p-2 text-left">Endereço</th>
                    <th className="border border-black p-2 text-left">E-mail da escola</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td className="border border-black p-2 font-mono">00</td><td className="border border-black p-2" colSpan={4}>Saída: SRE — {t.hora_saida}</td></tr>
                  {destinos.map(({ destino: d, index: i }) => (
                    <tr key={i} data-testid={`guide-destino-${i + 1}`}>
                      <td className="border border-black p-2 font-mono">{String(i + 1).padStart(2, "0")}</td>
                      <td className="border border-black p-2">{d.municipio}</td>
                      <td className="border border-black p-2">{d.local}</td>
                      <td className="border border-black p-2">{d.endereco}</td>
                      <td className="break-all border border-black p-2">{d.email || "—"}</td>
                    </tr>
                  ))}
                  {t.roteiro !== "Somente ida" && (
                    <tr><td className="border border-black p-2 font-mono">↩</td><td className="border border-black p-2" colSpan={4}>Retorno: SRE — previsão {t.hora_retorno}</td></tr>
                  )}
                </tbody>
              </table>
            </section>

            <section className="mt-6">
              <H2>Objetivo</H2>
              <p className="border border-black p-3 text-sm" data-testid="guide-objetivo">{t.objetivo}</p>
            </section>

            {t.observacoes && (
              <section className="mt-6" data-testid="guide-solicitante-observacoes">
                <H2>Observações do solicitante</H2>
                <p className="border border-black p-3 text-sm whitespace-pre-wrap">{t.observacoes}</p>
              </section>
            )}

            <section className="mt-6">
              <H2>Passageiros</H2>
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="bg-slate-100">
                    <th className="border border-black p-2 text-left">Passageiro</th>
                    <th className="border border-black p-2 text-left">Contato</th>
                    <th className="border border-black p-2 text-left">Diretoria / Setor</th>
                    <th className="border border-black p-2 text-left">Assinatura</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td className="border border-black p-2">{t.solicitante_nome} (solicitante)</td><td className="border border-black p-2">{t.solicitante_celular}{t.ramal ? ` · ramal ${t.ramal}` : ""}</td><td className="border border-black p-2">{t.diretoria}{t.setor ? ` / ${t.setor}` : ""}</td><td className="w-40 border border-black p-2 text-xs text-slate-500"></td></tr>
                  {(t.servidores ?? []).map((servidor, index) => (
                    <tr key={`${servidor.email}-${index}`} data-testid={`guide-servidor-${index + 1}`}>
                      <td className="border border-black p-2">{servidor.nome}</td>
                      <td className="border border-black p-2">{servidor.celular} · {servidor.email}</td>
                      <td className="border border-black p-2">{servidor.setor}</td>
                      <td className="border border-black p-2 text-xs text-slate-500">Assinatura</td>
                    </tr>
                  ))}
                  {g.caronas.map((c) => (
                    <tr key={c.protocolo} data-testid={`guide-carona-${c.protocolo}`}>
                      <td className="border border-black p-2">{c.nome} (carona {c.protocolo})</td>
                      <td className="border border-black p-2">{c.celular}{c.email ? ` · ${c.email}` : ""}</td>
                      <td className="border border-black p-2">{c.diretoria}</td>
                      <td className="border border-black p-2 text-xs text-slate-500">Assinatura</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>

            {t.admin_obs && (
              <section className="mt-6">
                <H2>Observações da administração</H2>
                <p className="border border-black p-3 text-sm">{t.admin_obs}</p>
              </section>
            )}

            <section className="mt-10 grid grid-cols-2 gap-8 text-sm">
              <div>
                <div className="border-t border-black pt-1 text-center text-xs">
                  {pcontas ? "Assinatura do solicitante" : nte ? "Solicitante — NTE" : "Motorista"}
                  {pcontas && (
                    <>
                      <p className="mt-1 text-sm font-semibold normal-case">{t.solicitante_nome}</p>
                      <p className="text-xs normal-case">Setor: {t.setor}</p>
                    </>
                  )}
                </div>
              </div>
              <div className="border-t border-black pt-1 text-center text-xs">
                {pcontas ? "Assinatura do diretor da escola" : "Diretor da escola"}
                {pcontas && destinos[0] && (
                  <p className="mt-1 text-sm font-semibold normal-case">{destinos[0].destino.local}</p>
                )}
              </div>
            </section>
            <p className="mt-8 text-right text-[10px] text-slate-500">Emitido em {fmtDateTime(g.emitido_em)} · SRE Frota</p>
          </>
        )}
      </div>
    </div>
  );
}

export default function DriverGuidePage() {
  const { tripId = "" } = useParams();
  const q = useQuery({ queryKey: ["admin", "guide", tripId], queryFn: () => apiGet<DriverGuide>(`/admin/trips/${tripId}/guia`), retry: false });
  if (q.error instanceof ApiError && q.error.status === 401) return <Navigate to="/login" replace />;
  return <GuideSheet g={q.data} loading={q.isLoading} error={q.isError ? "Guia indisponível no momento." : null} />;
}
