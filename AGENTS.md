# Cómo se trabaja en este repositorio

Integración de Home Assistant para avisar tareas de un calendario CalDAV a la
hora exacta de su alarma.

## Reglas

- **`tools/check.sh` es la verdad.** Si no pasa, no está listo: ruff, formato,
  tests, cabeceras SPDX, assets y versiones.
- **La lógica vive en `alarmas.py`**, que no importa Home Assistant. Todo lo que
  decide a qué hora se dispara se prueba ahí, con Python puro y sin HA.
- **`__init__.py` no tiene lógica de fechas.** Coordina, arma el timer con
  `async_track_point_in_time`, emite el evento y guarda el registro de enviados.
- **El sondeo no entrega.** El `getctag` solo descubre que el calendario cambió;
  si se agrega una consulta periódica, tiene que ser barata y sin efectos.
- **Una versión, un lugar.** Vive en `manifest.json`; el tag `vX.Y.Z` coincide con
  ella y con la sección del `CHANGELOG.md`.
- **Al publicar**, el fragmento de `.changes/` se mueve al `CHANGELOG.md`.

## Lo que no se hace

- No se leen archivos de `.storage`: las credenciales llegan por la entrada de
  configuración, ya descifradas por Home Assistant. Una integración que dependa
  de un almacén que cifre `config_entries` declara `after_dependencies` sobre él y
  reintenta con `ConfigEntryNotReady` si la entrada todavía llega cifrada.
- No se escribe en el calendario. Solo se lee.
- No se agrega una dependencia si el módulo estándar alcanza.
