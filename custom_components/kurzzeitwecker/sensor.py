"""Sensoren: Meldung, Übersicht und je Wecker Steckdose, Start, Ende,
Laufzeit und Restzeit. Zeiten sind in UTC gespeichert und werden von der
Oberfläche in Lokalzeit angezeigt."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import KurzzeitweckerConfigEntry
from .entity import KurzzeitweckerEntity
from .manager import Wecker, dauer_text


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KurzzeitweckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    m = entry.runtime_data
    entitaeten: list[SensorEntity] = [MeldungSensor(m, entry), UebersichtSensor(m, entry)]
    for nr in range(1, m.anzahl + 1):
        entitaeten += [
            WeckerSensor(m, entry, nr),
            WeckerZeitSensor(m, entry, nr, "start", "Start", "mdi:clock-start"),
            WeckerZeitSensor(m, entry, nr, "ende", "Ende", "mdi:clock-end"),
            WeckerDauerSensor(m, entry, nr, "laufzeit", "Laufzeit", "mdi:timer-sand"),
            WeckerDauerSensor(m, entry, nr, "restzeit", "Restzeit", "mdi:timer-outline"),
        ]
    async_add_entities(entitaeten)


class MeldungSensor(KurzzeitweckerEntity, SensorEntity):
    """Letzte Rückmeldung für den Nutzer."""

    _attr_icon = "mdi:message-text-outline"

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "meldung", "Meldung", "sensor")

    @property
    def native_value(self) -> str:
        return self.manager.meldung[:255]


class UebersichtSensor(KurzzeitweckerEntity, SensorEntity):
    """Anzahl laufender Wecker; Attribute: Einrichtung und laufende Wecker."""

    _attr_icon = "mdi:timer-cog-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "uebersicht", "Laufende Wecker", "sensor")

    @property
    def native_value(self) -> int:
        return len(self.manager.wecker)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        m = self.manager
        return {
            "anzahl_wecker": m.anzahl,
            "steckdosen": dict(m.steckdosen),
            "laufend": {
                str(nr): {
                    "steckdose": w.steckdose,
                    "name": m.name_von(w.steckdose),
                    "start": dt_util.as_local(w.start).isoformat(),
                    "ende": dt_util.as_local(w.ende).isoformat(),
                }
                for nr, w in sorted(m.wecker.items())
            },
        }


class _SlotBasis(KurzzeitweckerEntity, SensorEntity):
    def __init__(self, m, entry, nr: int, schluessel: str, name: str) -> None:
        super().__init__(m, entry, schluessel, name, "sensor")
        self.nr = nr

    @property
    def _wecker(self) -> Wecker | None:
        return self.manager.wecker.get(self.nr)


class WeckerSensor(_SlotBasis):
    """Name der Steckdose, die der Wecker gerade schaltet, sonst "frei"."""

    _attr_icon = "mdi:power-socket-de"

    def __init__(self, m, entry, nr: int) -> None:
        super().__init__(m, entry, nr, f"wecker_{nr}", f"Wecker {nr}")

    @property
    def native_value(self) -> str:
        w = self._wecker
        return self.manager.name_von(w.steckdose) if w else "frei"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        w = self._wecker
        if w is None:
            return {"steckdose": None}
        return {
            "steckdose": w.steckdose,
            "start": dt_util.as_local(w.start).isoformat(),
            "ende": dt_util.as_local(w.ende).isoformat(),
        }


class WeckerZeitSensor(_SlotBasis):
    """Start- oder Endzeitpunkt (Zeitstempel, Anzeige in Lokalzeit).

    Tipp fürs Dashboard: Zeile mit "format: total" zählt live (jede Sekunde)
    die Zeit seit Start bzw. bis Ende.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, m, entry, nr: int, art: str, name: str, icon: str) -> None:
        super().__init__(m, entry, nr, f"wecker_{nr}_{art}", f"Wecker {nr} {name}")
        self._art = art
        self._attr_icon = icon

    @property
    def native_value(self) -> datetime | None:
        w = self._wecker
        return getattr(w, self._art) if w else None


class WeckerDauerSensor(_SlotBasis):
    """Laufzeit bzw. Restzeit als "h:mm h" (aktualisiert alle 30 s)."""

    def __init__(self, m, entry, nr: int, art: str, name: str, icon: str) -> None:
        super().__init__(m, entry, nr, f"wecker_{nr}_{art}", f"Wecker {nr} {name}")
        self._art = art
        self._attr_icon = icon

    @property
    def native_value(self) -> str | None:
        w = self._wecker
        if w is None:
            return None
        jetzt = dt_util.utcnow()
        if self._art == "laufzeit":
            return dauer_text((jetzt - w.start).total_seconds())
        # Restzeit auf volle Minuten aufrunden (0:00 erst ganz am Ende)
        rest = max((w.ende - jetzt).total_seconds(), 0)
        return dauer_text(-(-rest // 60) * 60)
