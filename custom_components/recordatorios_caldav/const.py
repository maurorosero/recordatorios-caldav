# SPDX-License-Identifier: MIT
"""Constantes de Recordatorios CalDAV."""

DOMAIN = "recordatorios_caldav"
EVENT_VENCIDO = f"{DOMAIN}_vencido"

STORE_KEY = f"{DOMAIN}.state"
STORE_VERSION = 1

# Cada cuánto se pregunta el getctag (522 bytes). No entrega nada: solo descubre cambios.
SCAN = {"minutes": 5}
