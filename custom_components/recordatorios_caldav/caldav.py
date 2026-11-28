# SPDX-License-Identifier: MIT
"""Cliente CalDAV mínimo: getctag y lectura de VTODO."""

from __future__ import annotations

import aiohttp

PROPFIND_CTAG = """<?xml version="1.0"?>
<d:propfind xmlns:d="DAV:" xmlns:cs="http://calendarserver.org/ns/">
  <d:prop><cs:getctag/><d:sync-token/></d:prop>
</d:propfind>"""

REPORT_VTODO = """<?xml version="1.0"?>
<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
  <d:prop><c:calendar-data/></d:prop>
  <c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VTODO"/>
  </c:comp-filter></c:filter>
</c:calendar-query>"""


class CalDavError(Exception):
    """El servidor no respondió como se esperaba."""


def url_calendario(base: str, usuario: str, calendario: str) -> str:
    return f"{base.rstrip('/')}/remote.php/dav/calendars/{usuario}/{calendario}/"


async def _peticion(
    session: aiohttp.ClientSession, url: str, method: str, body: str, auth, depth: str
) -> str:
    try:
        async with session.request(
            method,
            url,
            data=body,
            headers={"Depth": depth, "Content-Type": "application/xml; charset=utf-8"},
            auth=auth,
            timeout=aiohttp.ClientTimeout(total=30),
        ) as resp:
            texto = await resp.text()
            if resp.status >= 400:
                raise CalDavError(f"{method} {resp.status}")
            return texto
    except aiohttp.ClientError as err:
        raise CalDavError(str(err)) from err


async def getctag(session: aiohttp.ClientSession, url: str, auth) -> str | None:
    """El tag de la colección. Si no cambió, no hay nada que leer."""
    texto = await _peticion(session, url, "PROPFIND", PROPFIND_CTAG, auth, "0")
    for marca in ("getctag", "sync-token"):
        inicio = texto.find(f":{marca}>")
        if inicio != -1:
            fin = texto.find("<", inicio)
            valor = texto[inicio + len(marca) + 2 : fin].strip()
            if valor:
                return valor
    return None


async def leer_vtodos(session: aiohttp.ClientSession, url: str, auth) -> str:
    return await _peticion(session, url, "REPORT", REPORT_VTODO, auth, "1")
