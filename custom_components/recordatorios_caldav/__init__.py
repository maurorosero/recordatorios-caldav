# SPDX-License-Identifier: MIT
"""Recordatorios CalDAV: dispara el aviso de una tarea a la hora exacta.

El sondeo es solo para descubrir cambios: se pregunta el getctag del calendario
(522 bytes). La entrega la hace un timer (`async_track_point_in_time`), así que
la hora del aviso no depende de la latencia del sondeo.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_time, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .alarmas import avisos as calcular_avisos
from .caldav import CalDavError, getctag, leer_vtodos, url_calendario
from .const import DOMAIN, EVENT_VENCIDO, SCAN, STORE_KEY, STORE_VERSION

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor"]


DATOS = ("url", "username", "password", "calendar")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Si el almacén cifra config_entries y todavía no descifró, la entrada trae
    # el sobre en vez de los datos: se reintenta, no se falla.
    faltan = [clave for clave in DATOS if clave not in entry.data]
    if faltan:
        raise ConfigEntryNotReady(f"la entrada todavía no trae {', '.join(faltan)}")
    runtime = Recordatorios(hass, entry)
    await runtime.async_iniciar()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime
    entry.runtime_data = runtime
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    runtime: Recordatorios = hass.data[DOMAIN].get(entry.entry_id)
    if runtime:
        runtime.async_detener()
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok


class Recordatorios:
    """Lee el calendario, arma el próximo aviso y lo dispara."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        datos = entry.data
        self.url = url_calendario(datos["url"], datos["username"], datos["calendar"])
        self.auth = aiohttp.BasicAuth(datos["username"], datos["password"])
        self.store = Store(hass, STORE_VERSION, f"{STORE_KEY}.{entry.entry_id}")
        self.ctag: str | None = None
        self.avisos: list[dict] = []
        self.enviados: list[str] = []
        self.proximo: datetime | None = None
        self._cancelar_timer: CALLBACK_TYPE | None = None
        self._cancelar_scan: CALLBACK_TYPE | None = None
        self._listeners: list[CALLBACK_TYPE] = []

    # ------------------------------------------------------------------ ciclo
    async def async_iniciar(self) -> None:
        guardado = await self.store.async_load() or {}
        self.ctag = guardado.get("ctag")
        self.enviados = guardado.get("enviados", [])
        await self.async_actualizar(forzar=True)
        self._cancelar_scan = async_track_time_interval(self.hass, self._scan, timedelta(**SCAN))

    def async_detener(self) -> None:
        if self._cancelar_timer:
            self._cancelar_timer()
            self._cancelar_timer = None
        if self._cancelar_scan:
            self._cancelar_scan()
            self._cancelar_scan = None

    async def _scan(self, _ahora: datetime) -> None:
        await self.async_actualizar()

    async def async_actualizar(self, forzar: bool = False) -> None:
        """Pregunta el tag; si cambió (o se fuerza), relee el calendario."""
        session = async_get_clientsession(self.hass)
        try:
            tag = await getctag(session, self.url, self.auth)
            if not forzar and tag is not None and tag == self.ctag:
                return
            texto = await leer_vtodos(session, self.url, self.auth)
        except CalDavError as err:
            _LOGGER.warning("No pude leer el calendario: %s", err)
            return
        ahora = dt_util.utcnow()
        self.avisos = calcular_avisos(texto, ahora)
        self.ctag = tag
        self.enviados = [k for k in self.enviados if k in {a["key"] for a in self.avisos}]
        await self._guardar()
        self._armar()
        self._notificar()

    # ------------------------------------------------------------------ timer
    def _armar(self) -> None:
        if self._cancelar_timer:
            self._cancelar_timer()
            self._cancelar_timer = None
        ahora = dt_util.utcnow()
        pendientes = [
            a
            for a in self.avisos
            if a["key"] not in self.enviados and dt_util.parse_datetime(a["aviso"]) > ahora
        ]
        if not pendientes:
            self.proximo = None
            return
        siguiente = min(pendientes, key=lambda a: dt_util.parse_datetime(a["aviso"]))
        self.proximo = dt_util.parse_datetime(siguiente["aviso"])
        self._cancelar_timer = async_track_point_in_time(self.hass, self._disparar, self.proximo)

    @callback
    def _disparar(self, _ahora: datetime) -> None:
        objetivo = self.proximo
        if objetivo is None:
            return
        for aviso in self.avisos:
            if aviso["key"] in self.enviados:
                continue
            if dt_util.parse_datetime(aviso["aviso"]) <= objetivo:
                self.enviados.append(aviso["key"])
                self.hass.bus.async_fire(EVENT_VENCIDO, aviso)
                _LOGGER.info("Aviso disparado: %s · %s", aviso["tarea"], aviso["aviso"])
        self.hass.async_create_task(self._guardar())
        # La ocurrencia siguiente de una tarea que repite se calcula en la relectura.
        self.hass.async_create_task(self.async_actualizar(forzar=True))

    # ------------------------------------------------------------------ apoyo
    async def _guardar(self) -> None:
        await self.store.async_save({"ctag": self.ctag, "enviados": self.enviados[-200:]})

    @callback
    def add_listener(self, cb: CALLBACK_TYPE) -> CALLBACK_TYPE:
        self._listeners.append(cb)

        @callback
        def quitar() -> None:
            if cb in self._listeners:
                self._listeners.remove(cb)

        return quitar

    @callback
    def _notificar(self) -> None:
        for cb in list(self._listeners):
            cb()
