# SPDX-License-Identifier: MIT
"""El cálculo del próximo aviso: la parte que decide a qué hora se dispara."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.recordatorios_caldav.alarmas import (
    a_fecha,
    aviso_de,
    avisos,
    desplegar,
    duracion_iso,
    ocurrencia_vigente,
    propiedad,
)

TZ = ZoneInfo("America/Panama")
AHORA = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)


def vtodo(cuerpo: str, alarmas: str = "", extra: str = "") -> str:
    return f"BEGIN:VTODO\nUID:uid-1\nSUMMARY:Tarea de prueba\n{extra}{cuerpo}\n{alarmas}END:VTODO"


def alarma(trigger: str, extra: str = "") -> str:
    return (
        f"BEGIN:VALARM\nACTION:DISPLAY\nDESCRIPTION:Aviso\n{extra}TRIGGER:{trigger}\nEND:VALARM\n"
    )


class TestFechas:
    def test_utc(self):
        assert a_fecha("20261129T130000Z") == datetime(2026, 11, 29, 13, 0, tzinfo=UTC)

    def test_flotante_va_a_la_zona_de_casa(self):
        assert a_fecha("20261129T130000").tzinfo == TZ

    def test_solo_fecha(self):
        assert a_fecha("20261129") == datetime(2026, 11, 29, tzinfo=TZ)

    def test_vacio(self):
        assert a_fecha(None) is None


class TestDuraciones:
    @pytest.mark.parametrize(
        ("valor", "esperado"),
        [
            ("PT30M", timedelta(minutes=30)),
            ("-PT15M", timedelta(minutes=-15)),
            ("PT1H30M", timedelta(minutes=90)),
            ("P1D", timedelta(days=1)),
            ("", timedelta(0)),
            ("basura", timedelta(0)),
        ],
    )
    def test_duracion_iso(self, valor, esperado):
        assert duracion_iso(valor) == esperado


class TestPropiedades:
    def test_lee_la_propiedad(self):
        assert propiedad("SUMMARY:Comprar cable\nDUE:20261129", "SUMMARY") == "Comprar cable"

    def test_ignora_parametros(self):
        assert propiedad("TRIGGER;RELATED=END:-PT1H", "TRIGGER") == "-PT1H"

    def test_no_confunde_prefijos(self):
        assert propiedad("DUE:20261129", "DTSTART") is None

    def test_despliega_lineas_partidas(self):
        # RFC 5545: el pliegue agrega CRLF + un espacio; el espacio del contenido
        # queda antes del CRLF, así que al desplegar la frase sigue teniendo su espacio.
        partido = "DESCRIPTION:una nota muy \r\n larga que sigue"
        assert desplegar(partido) == "DESCRIPTION:una nota muy larga que sigue"


class TestOcurrencia:
    def test_sin_regla_devuelve_el_inicio(self):
        inicio = datetime(2026, 1, 1, tzinfo=UTC)
        assert ocurrencia_vigente(inicio, {}, AHORA) == inicio

    def test_diaria_avanza_al_dia_de_hoy(self):
        inicio = datetime(2026, 11, 26, 13, 0, tzinfo=UTC)
        assert ocurrencia_vigente(inicio, {"FREQ": "DAILY"}, AHORA) == datetime(
            2026, 11, 28, 13, 0, tzinfo=UTC
        )

    def test_count_agotado_devuelve_none(self):
        inicio = datetime(2026, 11, 1, 13, 0, tzinfo=UTC)
        assert ocurrencia_vigente(inicio, {"FREQ": "DAILY", "COUNT": "3"}, AHORA) is None

    def test_until_vencido_devuelve_none(self):
        inicio = datetime(2026, 11, 1, 13, 0, tzinfo=UTC)
        regla = {"FREQ": "DAILY", "UNTIL": "20261105T000000Z"}
        assert ocurrencia_vigente(inicio, regla, AHORA) is None


class TestAviso:
    def test_alarma_relativa_al_vencimiento(self):
        tarea = vtodo("DUE:20261129T130000Z", alarma("-PT30M"))
        assert aviso_de(tarea, AHORA)["aviso"] == "2026-11-29T12:30:00+00:00"

    def test_tarea_diaria_toma_la_ocurrencia_de_hoy(self):
        tarea = vtodo(
            "DTSTART:20261126T130000Z\nDUE:20261126T130000Z\nRRULE:FREQ=DAILY", alarma("-PT15M")
        )
        assert aviso_de(tarea, AHORA)["aviso"] == "2026-11-28T12:45:00+00:00"

    def test_alarma_absoluta(self):
        tarea = vtodo("DUE:20261201T130000Z", alarma("20261201T120000Z"))
        assert aviso_de(tarea, AHORA)["aviso"] == "2026-12-01T12:00:00+00:00"

    def test_relativa_al_fin(self):
        alarmas = (
            "BEGIN:VALARM\nACTION:DISPLAY\nDESCRIPTION:Aviso\n"
            "TRIGGER;RELATED=END:-PT1H\nEND:VALARM\n"
        )
        tarea = vtodo("DTSTART:20261129T120000Z\nDUE:20261129T133000Z", alarmas)
        assert aviso_de(tarea, AHORA)["aviso"] == "2026-11-29T12:30:00+00:00"

    def test_repeat_con_duration(self):
        alarmas = (
            "BEGIN:VALARM\nACTION:DISPLAY\nREPEAT:2\nDURATION:PT5M\n"
            "TRIGGER:20261201T120000Z\nEND:VALARM\n"
        )
        tarea = vtodo("DUE:20261201T130000Z", alarmas)
        assert aviso_de(tarea, AHORA)["aviso"] == "2026-12-01T12:00:00+00:00"

    def test_sin_valarm(self):
        assert aviso_de(vtodo("DUE:20261129T130000Z"), AHORA) is None

    def test_aviso_ya_pasado(self):
        tarea = vtodo("DUE:20261127T130000Z", alarma("-PT30M"))
        assert aviso_de(tarea, AHORA) is None

    def test_trae_la_tarea_y_la_nota(self):
        tarea = vtodo("DUE:20261129T130000Z\nDESCRIPTION:Comprar el cable largo", alarma("-PT30M"))
        aviso = aviso_de(tarea, AHORA)
        assert aviso["tarea"] == "Tarea de prueba"
        assert aviso["nota"] == "Comprar el cable largo"
        assert aviso["uid"] == "uid-1"


class TestLista:
    def test_omite_completadas_y_ordenada(self):
        texto = "\n".join(
            [
                "BEGIN:VCALENDAR",
                vtodo("DUE:20261130T130000Z", alarma("-PT0M"), "STATUS:COMPLETED\n"),
                vtodo("DUE:20261129T130000Z", alarma("-PT0M")),
                "END:VCALENDAR",
            ]
        )
        salida = avisos(texto, AHORA)
        assert len(salida) == 1
        assert salida[0]["aviso"] == "2026-11-29T13:00:00+00:00"

    def test_dos_tareas_mismo_aviso_claves_distintas(self):
        texto = (
            "BEGIN:VCALENDAR\n"
            + vtodo("DUE:20261129T130000Z", alarma("-PT0M"))
            + vtodo("DUE:20261129T130000Z", alarma("-PT0M")).replace("uid-1", "uid-2")
            + "\nEND:VCALENDAR"
        )
        salida = avisos(texto, AHORA)
        assert len(salida) == 2
        assert len({a["key"] for a in salida}) == 2
