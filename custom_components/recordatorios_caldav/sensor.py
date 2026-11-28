# SPDX-License-Identifier: MIT
"""Sensor del próximo aviso armado."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([ProximoAviso(entry.runtime_data, entry)])


class ProximoAviso(SensorEntity):
    """Cuándo está armado el próximo aviso del calendario."""

    _attr_has_entity_name = True
    _attr_name = "Próximo aviso"
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, runtime, entry: ConfigEntry) -> None:
        self._runtime = runtime
        self._attr_unique_id = f"{entry.entry_id}_proximo_aviso"
        self._attr_device_info = DeviceInfo(
            identifiers={("recordatorios_caldav", entry.entry_id)},
            name=f"Recordatorios {entry.title}",
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="CalDAV",
            model="Tareas con alarma",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self._runtime.add_listener(self.async_write_ha_state))

    @property
    def native_value(self):
        return self._runtime.proximo

    @property
    def extra_state_attributes(self) -> dict:
        proximo = self._runtime.proximo
        if proximo is None:
            return {"avisos_pendientes": len(self._runtime.avisos)}
        aviso = next((a for a in self._runtime.avisos if a["aviso"] == proximo.isoformat()), {})
        return {
            "tarea": aviso.get("tarea"),
            "nota": aviso.get("nota"),
            "vence": aviso.get("vence"),
            "avisos_pendientes": len(self._runtime.avisos),
        }
