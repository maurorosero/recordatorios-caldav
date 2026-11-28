<!-- SPDX-License-Identifier: MIT -->
# Changelog

## 0.1.10

Primera versión publicada.

- Lee las tareas (VTODO) de una lista de Nextcloud por CalDAV y calcula el
  próximo aviso de cada una: `RRULE`, `VALARM` relativos y absolutos,
  `RELATED=END` y `REPEAT`/`DURATION`.
- Dispara el aviso a la hora exacta con `async_track_point_in_time`; el sondeo
  del `getctag` (522 bytes) solo sirve para descubrir cambios.
- Emite el evento `recordatorios_caldav_vencido` con la tarea, la nota, el
  vencimiento y la hora del aviso.
- Sensor `Próximo aviso` con lo que está armado y los avisos pendientes.
- Credenciales dentro de la entrada de configuración: las cifra en reposo
  cualquier almacén que cifre `config_entries`, sin leer archivos.
- Registro de enviados con `Store`, para no repetir un aviso ya disparado.
- Se carga después de un almacén que cifre `config_entries` (`after_dependencies`)
  y, si la entrada todavía trae el sobre, reintenta con `ConfigEntryNotReady`
  en vez de fallar el arranque.
