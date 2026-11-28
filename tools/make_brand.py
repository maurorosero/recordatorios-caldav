# SPDX-License-Identifier: MIT
"""Dibuja icon.png y logo.png sin dependencias (PNG a mano con zlib)."""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

FONDO = (16, 24, 40, 255)
HOJA = (245, 247, 250, 255)
ANILLO = (212, 160, 74, 255)
CAMPANA = (212, 160, 74, 255)


def dentro_redondeado(x: int, y: int, lado: int, radio: int) -> bool:
    if radio <= x < lado - radio or radio <= y < lado - radio:
        return True
    cx = radio if x < radio else lado - radio - 1
    cy = radio if y < radio else lado - radio - 1
    return (x - cx) ** 2 + (y - cy) ** 2 <= radio**2


def dibujar(lado: int) -> bytes:
    filas = []
    m = lado * 0.10          # margen
    hoja_x0, hoja_y0 = m, m * 1.5
    hoja_x1, hoja_y1 = lado - m, lado - m
    cabecera = hoja_y0 + (hoja_y1 - hoja_y0) * 0.22

    for y in range(lado):
        fila = bytearray([0])
        for x in range(lado):
            if not dentro_redondeado(x, y, lado, int(lado * 0.22)):
                fila += bytes(FONDO[:3] + (0,))
                continue
            color = FONDO
            if hoja_x0 <= x <= hoja_x1:
                if cabecera <= y <= hoja_y1:
                    color = HOJA
                elif hoja_y0 <= y <= cabecera:
                    color = ANILLO
            # dos anillos de encuadernación
            for cx in (hoja_x0 + (hoja_x1 - hoja_x0) * 0.3, hoja_x0 + (hoja_x1 - hoja_x0) * 0.7):
                if abs(x - cx) <= lado * 0.022 and hoja_y0 - lado * 0.06 <= y <= cabecera:
                    color = ANILLO
            # días del calendario: dos filas de puntos
            for fx, fy in ((0.28, 0.52), (0.50, 0.52), (0.72, 0.52), (0.28, 0.74), (0.50, 0.74)):
                bx, by, r = lado * fx, lado * fy, lado * 0.052
                if (x - bx) ** 2 + (y - by) ** 2 <= r**2:
                    color = CAMPANA
            fila += bytes(color[:3] + (255,))
        filas.append(bytes(fila))
    crudo = b"".join(filas)

    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(
            ">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF
        )

    cabecera_png = struct.pack(">IIBBBBB", lado, lado, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + trozo(b"IHDR", cabecera_png)
        + trozo(b"IDAT", zlib.compress(crudo, 9))
        + trozo(b"IEND", b"")
    )


def main() -> int:
    destino = Path(__file__).resolve().parents[1] / "custom_components" / "recordatorios_caldav" / "brand"
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, lado in (("icon.png", 256), ("logo.png", 256)):
        (destino / nombre).write_bytes(dibujar(lado))
        print(f"{nombre}: {lado}x{lado}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
