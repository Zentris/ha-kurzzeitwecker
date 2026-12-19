"""Kennung einer Steckdose: fester, lesbarer Teil ihrer Entitäts-IDs.

Beispiel: "Diele Steckdose Gelb" -> "diele_steckdose_gelb"
          -> sensor.kzw_diele_steckdose_gelb_restzeit

Die Kennung wird einmal beim Anlegen vergeben und bei Umbenennung nicht
geändert, damit Karten und Automationen weiter funktionieren.
"""

from __future__ import annotations

from collections.abc import Iterable

from homeassistant.util import slugify


def neue_kennung(name: str, vergeben: Iterable[str]) -> str:
    """Kennung aus dem Namen bilden; bei Gleichheit _2, _3 … anhängen."""
    basis = slugify(name) or "steckdose"
    belegt = set(vergeben)
    kennung, n = basis, 2
    while kennung in belegt:
        kennung, n = f"{basis}_{n}", n + 1
    return kennung
