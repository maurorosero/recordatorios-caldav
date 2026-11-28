# Recordatorios CalDAV

Avisa a la hora exacta de la alarma de una tarea de Nextcloud. Sin sondeo para
entregar: el sondeo solo sirve para descubrir que el calendario cambió.

La integración lee las tareas (VTODO) de una lista por CalDAV, calcula el
próximo aviso de cada una y arma un timer. Cuando llega la hora emite el evento
`recordatorios_caldav_vencido`; la notificación la hace una automatización, así
el texto queda en tu YAML y no dentro de una integración de terceros.

## Qué resuelve

Una tarea con alarma (`VALARM`) tiene una hora concreta. Si esa hora se calcula
consultando el calendario cada cinco minutos, el aviso llega hasta cinco minutos
tarde, y consultar el calendario entero cada cinco minutos es caro. Acá la
consulta pide solo el `getctag` de la colección —unas decenas de bytes— y el
disparo lo hace `async_track_point_in_time`, que despierta al segundo.

## Instalación

Por HACS, como repositorio propio: **HACS → Integraciones → ⋮ → Repositorios
personalizados**, y agregá `maurorosero/recordatorios-caldav` como *Integration*.

A mano: copiá `custom_components/recordatorios_caldav/` a la carpeta
`custom_components` de tu configuración y reiniciá Home Assistant.

Después: **Ajustes → Dispositivos y servicios → Añadir integración →
Recordatorios CalDAV**, con la URL del servidor, el usuario, la contraseña y el
nombre de la lista (por ejemplo `mrhome`).

Las credenciales quedan en la entrada de configuración. Si usás un almacén que
cifra `config_entries` en reposo, se cifran con el resto: la integración nunca
lee archivos, recibe los datos ya descifrados por Home Assistant.

## El evento

```yaml
event_type: recordatorios_caldav_vencido
data:
  tarea: "IDAAN - Revisión del saldo"
  nota: "Revisar el caso en la agencia."
  uid: "8f14e45f-..."
  vence: "2026-12-01T13:00:00+00:00"
  ocurrencia: "2026-12-01T13:00:00+00:00"
  aviso: "2026-12-01T12:30:00+00:00"
  key: "8f14e45f-...|2026-12-01T12:30:00+00:00"
```

Automatización de ejemplo, publicando por ntfy:

```yaml
- id: recordatorio_caldav_vencido
  alias: Recordatorio de tareas por CalDAV
  triggers:
    - trigger: event
      event_type: recordatorios_caldav_vencido
  actions:
    - action: notify.send_message
      target:
        entity_id: notify.mrhome
      data:
        title: "Recordatorio · {{ trigger.event.data.tarea }}"
        message: >-
          {{ trigger.event.data.nota or trigger.event.data.tarea }}
          · aviso {{ as_timestamp(trigger.event.data.aviso)
          | timestamp_custom('%d/%m %H:%M') }}
  mode: queued
```

## El sensor

`sensor.<lista>_proximo_aviso` dice qué está armado ahora, con la tarea, la nota
y el vencimiento como atributos, y cuántos avisos hay pendientes. Es la forma de
ver, sin mirar los registros, que la integración está viva.

## Cómo decide la hora

- `VALARM` relativos (`-PT30M`) y absolutos (`20261201T120000Z`).
- `RELATED=END` usa el vencimiento como base.
- `REPEAT` con `DURATION` genera los avisos encadenados.
- `RRULE` diaria, semanal, mensual y anual, con `INTERVAL`, `COUNT` y `UNTIL`.
- Las tareas `COMPLETED` y `CANCELLED` no avisan.

## Límites, dichos

- Si Home Assistant está apagado a la hora del aviso, ese aviso se pierde: el
  timer no existe. No hay recuperación de avisos vencidos.
- Después de disparar, la ocurrencia siguiente de una tarea que repite se arma
  en la relectura (hasta cinco minutos después).
- No sincroniza nada: lee el calendario, no lo escribe.

## Desarrollo

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements_test.txt
tools/check.sh
```

## Licencia

MIT · Mauro Rosero Pérez
