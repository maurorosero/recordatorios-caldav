# SPDX-License-Identifier: MIT
"""Carga el paquete sin ejecutar `__init__.py`, que importa Home Assistant.

Así las pruebas del cálculo de avisos corren con Python pelado: `alarmas.py` no
depende de HA y ahí está toda la lógica que decide la hora del disparo.
"""

import sys
import types
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PAQUETE = RAIZ / "custom_components" / "recordatorios_caldav"

for nombre, ruta in (
    ("custom_components", RAIZ / "custom_components"),
    ("custom_components.recordatorios_caldav", PAQUETE),
):
    if nombre not in sys.modules:
        modulo = types.ModuleType(nombre)
        modulo.__path__ = [str(ruta)]
        sys.modules[nombre] = modulo

sys.path.insert(0, str(RAIZ))
