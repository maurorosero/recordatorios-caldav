# SPDX-License-Identifier: MIT
"""Configuración por interfaz: URL, usuario, contraseña y calendario."""

from __future__ import annotations

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .caldav import CalDavError, getctag, url_calendario
from .const import DOMAIN

ESQUEMA = vol.Schema(
    {
        vol.Required("url"): str,
        vol.Required("username"): str,
        vol.Required("password"): str,
        vol.Required("calendar", default="mrhome"): str,
    }
)


class RecordatoriosConfigFlow(ConfigFlow, domain=DOMAIN):
    """Alta de un calendario de recordatorios."""

    VERSION = 1

    async def async_step_user(self, datos: dict | None = None) -> ConfigFlowResult:
        errores: dict[str, str] = {}
        if datos is not None:
            url = datos["url"].rstrip("/")
            calendario = datos["calendar"].strip()
            await self.async_set_unique_id(f"{url}#{datos['username']}#{calendario}")
            self._abort_if_unique_id_configured()
            session = async_get_clientsession(self.hass)
            auth = aiohttp.BasicAuth(datos["username"], datos["password"])
            try:
                await getctag(session, url_calendario(url, datos["username"], calendario), auth)
            except CalDavError:
                errores["base"] = "cannot_connect"
            else:
                return self.async_create_entry(
                    title=calendario,
                    data={**datos, "url": url, "calendar": calendario},
                )
        return self.async_show_form(step_id="user", data_schema=ESQUEMA, errors=errores)
