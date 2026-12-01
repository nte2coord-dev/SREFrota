"""Emergent managed email (Resend) — transactional notifications only. Bodies are server-side templates."""

import ipaddress
import logging
import os
import re
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

EMAIL_BASE_URL = "https://integrations.emergentagent.com"
EMAIL_KEY = os.environ.get("EMERGENT_EMAIL_KEY", "")
EMAIL_FROM_NAME = os.environ.get("EMAIL_FROM_NAME", "SRE Frota")
EMAIL_REPLY_TO = os.environ.get("EMAIL_REPLY_TO")

_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host: str) -> bool:
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown: str, real: str) -> bool:
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject: str, html: str) -> None:
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} ≠ real link host {real!r} (G3)")


async def send_email(*, to: str, subject: str, html: str) -> str | None:
    """Best-effort send; never raises (runs as a background task)."""
    if not EMAIL_KEY or not to:
        return None
    try:
        _assert_safe_email(subject, html)
        payload = {"to": [to], "subject": subject, "html": html, "from_name": EMAIL_FROM_NAME}
        if EMAIL_REPLY_TO:
            payload["contact_email"] = EMAIL_REPLY_TO
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(f"{EMAIL_BASE_URL}/api/v1/email/send",
                                     headers={"X-Email-Key": EMAIL_KEY}, json=payload)
        if resp.status_code >= 400:
            code = ""
            try:
                code = resp.json().get("code", "")
            except ValueError:
                pass
            logger.warning("Email send refused (%s %s): %s", resp.status_code, code, resp.text)
            return None
        return resp.json().get("id")
    except Exception as exc:
        logger.error("Email send error: %s", exc)
        return None


def _fmt_date(iso: str) -> str:
    try:
        y, m, d = iso.split("-")
        return f"{d}/{m}/{y}"
    except ValueError:
        return iso


def render(title: str, greeting_name: str, lines: list[tuple[str, str]], message: str) -> str:
    rows = "".join(
        f'<tr><td style="padding:6px 0;color:#64748b;font-size:13px;width:170px">{escape(k)}</td>'
        f'<td style="padding:6px 0;color:#0f172a;font-size:14px;font-weight:600">{escape(v)}</td></tr>'
        for k, v in lines
    )
    return (
        '<table role="presentation" width="100%" style="background:#f8fafc"><tr><td style="padding:24px">'
        '<table role="presentation" width="100%" style="max-width:560px;margin:0 auto;background:#ffffff;'
        'border:1px solid #e2e8f0;border-radius:12px"><tr><td style="padding:24px;font-family:Arial,sans-serif">'
        f'<p style="margin:0 0 4px;font-size:12px;letter-spacing:1px;color:#1e3a8a;font-weight:700">{escape(EMAIL_FROM_NAME.upper())}</p>'
        f'<h2 style="margin:0 0 16px;color:#0f172a;font-size:20px">{escape(title)}</h2>'
        f'<p style="color:#334155;font-size:14px">Olá, {escape(greeting_name)}.</p>'
        f'<p style="color:#334155;font-size:14px">{escape(message)}</p>'
        f'<table role="presentation" width="100%" style="margin-top:12px;border-top:1px solid #e2e8f0">{rows}</table>'
        f'<p style="margin-top:24px;font-size:12px;color:#94a3b8">Mensagem automática enviada por {escape(EMAIL_FROM_NAME)}. '
        'Acompanhe seu pedido pelo número de protocolo no portal de solicitações.</p>'
        '</td></tr></table></td></tr></table>'
    )


fmt_date = _fmt_date
