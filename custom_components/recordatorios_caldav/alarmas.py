# SPDX-License-Identifier: MIT
"""Lectura de VTODO y cálculo del próximo aviso.

Portado del intérprete que ya funcionaba (recordatorios.py), que se validó contra
las tareas reales: RRULE, VALARM relativos y absolutos, RELATED=END y REPEAT.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Panama")


def desplegar(texto: str) -> str:
    """Deshace el plegado de líneas de iCalendar."""
    return re.sub(r"\r?\n[ \t]", "", texto).replace("&#13;", "")


def propiedad(bloque: str, nombre: str) -> str | None:
    m = re.search(rf"^{nombre}[^:\r\n]*:(.*)$", bloque, re.M)
    return m.group(1).strip() if m else None


def a_fecha(valor: str | None) -> datetime | None:
    if not valor:
        return None
    valor = valor.strip()
    if valor.endswith("Z"):
        return datetime.strptime(valor, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    if "T" in valor:
        # sin Z y sin TZID es hora local (flotante): se ancla a la zona de casa
        return datetime.strptime(valor[:15], "%Y%m%dT%H%M%S").replace(tzinfo=TZ)
    return datetime.combine(datetime.strptime(valor, "%Y%m%d").date(), time.min, tzinfo=TZ)


def duracion_iso(valor: str | None) -> timedelta:
    if not valor:
        return timedelta(0)
    signo = -1 if valor.startswith("-") else 1
    v = valor.lstrip("+-").strip()
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", v)
    if not m:
        return timedelta(0)
    d, h, mi, s = (int(x) if x else 0 for x in m.groups())
    return signo * timedelta(days=d, hours=h, minutes=mi, seconds=s)


def regla_rrule(valor: str | None) -> dict:
    if not valor:
        return {}
    partes = {}
    for trozo in valor.split(";"):
        if "=" in trozo:
            k, v = trozo.split("=", 1)
            partes[k.strip().upper()] = v.strip()
    return partes


def _sumar_periodo(actual: datetime, freq: str, intervalo: int) -> datetime:
    if freq == "DAILY":
        return actual + timedelta(days=intervalo)
    if freq == "WEEKLY":
        return actual + timedelta(weeks=intervalo)
    meses = intervalo if freq == "MONTHLY" else intervalo * 12
    total = actual.month - 1 + meses
    anio = actual.year + total // 12
    mes = total % 12 + 1
    for dia in (actual.day, 30, 29, 28):
        try:
            return actual.replace(year=anio, month=mes, day=min(dia, actual.day))
        except ValueError:
            continue
    return actual.replace(year=anio, month=mes, day=28)


def ocurrencia_vigente(inicio: datetime | None, regla: dict, ahora: datetime) -> datetime | None:
    """La ocurrencia que corresponde ahora: la de hoy si no pasó, o la siguiente."""
    if inicio is None:
        return None
    if not regla:
        return inicio
    freq = regla.get("FREQ", "")
    if freq not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY"):
        return inicio
    intervalo = int(regla.get("INTERVAL", "1") or 1)
    until = a_fecha(regla.get("UNTIL")) if regla.get("UNTIL") else None
    cuenta = int(regla["COUNT"]) if str(regla.get("COUNT", "")).isdigit() else None
    actual, n = inicio, 0
    while actual < ahora - timedelta(minutes=5):
        actual = _sumar_periodo(actual, freq, intervalo)
        n += 1
        if cuenta is not None and n >= cuenta:
            return None
        if until and actual > until:
            return None
        if n > 5000:
            return None
    return actual


def aviso_de(todo: str, ahora: datetime) -> dict | None:
    """El próximo aviso de un VTODO, o None si no tiene o ya no aplica."""
    alarmas = re.findall(r"BEGIN:VALARM(.*?)END:VALARM", todo, re.S)
    if not alarmas:
        return None
    inicio = a_fecha(propiedad(todo, "DTSTART"))
    vence = a_fecha(propiedad(todo, "DUE"))
    regla = regla_rrule(propiedad(todo, "RRULE"))
    hay_fechas = inicio is not None or vence is not None
    ocurrencia = ocurrencia_vigente(inicio or vence, regla, ahora) if hay_fechas else None

    candidatos: list[datetime] = []
    for a in alarmas:
        disparador = propiedad(a, "TRIGGER")
        if disparador is None:
            continue
        cabecera = re.search(r"TRIGGER[^:]*:", a)
        relativo_a_fin = bool(cabecera and "RELATED=END" in cabecera.group(0))
        if re.fullmatch(r"[+-]?P.*", disparador):
            if not hay_fechas or ocurrencia is None:
                continue
            base = (
                ocurrencia + (vence - (inicio or vence))
                if (relativo_a_fin and vence)
                else ocurrencia
            )
            candidatos.append(base + duracion_iso(disparador))
        else:
            momento = a_fecha(disparador.replace("-", "").replace(":", ""))
            if momento is None:
                continue
            rep, dur = propiedad(a, "REPEAT"), propiedad(a, "DURATION")
            if rep and str(rep).isdigit() and dur:
                paso = duracion_iso(dur)
                if paso > timedelta(0):
                    candidatos.extend(momento + paso * k for k in range(int(rep) + 1))
                    continue
            candidatos.append(momento)

    futuros = sorted(c for c in candidatos if c >= ahora - timedelta(minutes=5))
    if not futuros:
        return None
    proximo = futuros[0]
    cuerpo = re.sub(r"BEGIN:VALARM.*?END:VALARM", "", todo, flags=re.S)
    return {
        "tarea": (propiedad(todo, "SUMMARY") or "").strip(),
        "nota": (propiedad(cuerpo, "DESCRIPTION") or "").strip(),
        "uid": (propiedad(todo, "UID") or "").strip(),
        "vence": vence.isoformat() if vence else None,
        "ocurrencia": ocurrencia.isoformat() if ocurrencia else None,
        "aviso": proximo.isoformat(),
    }


def avisos(texto: str, ahora: datetime) -> list[dict]:
    """Todos los avisos futuros de un calendario, uno por tarea."""
    salida = []
    for todo in re.findall(r"BEGIN:VTODO.*?END:VTODO", desplegar(texto), re.S):
        estado = (propiedad(todo, "STATUS") or "NEEDS-ACTION").upper()
        if estado in ("COMPLETED", "CANCELLED"):
            continue
        aviso = aviso_de(todo, ahora)
        if aviso:
            aviso["key"] = f"{aviso['uid']}|{aviso['aviso']}"
            salida.append(aviso)
    salida.sort(key=lambda x: x["aviso"])
    return salida
