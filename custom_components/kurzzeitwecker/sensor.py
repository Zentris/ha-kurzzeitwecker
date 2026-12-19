"""Sensoren.

Zentrales Gerät "Kurzzeitwecker":
  sensor.kurzzeitwecker_meldung      letzte Rückmeldung (Klartext)
  sensor.kurzzeitwecker_uebersicht   Anzahl laufender Wecker, Attribut "laufend"

Je Steckdose (Beispiel Kennung "diele_steckdose_gelb"):
  sensor.kzw_diele_steckdose_gelb_status    Bereit / Läuft / Nicht erreichbar
  sensor.kzw_diele_steckdose_gelb_start     Startzeit (Zeitstempel)
  sensor.kzw_diele_steckdose_gelb_ende      Endzeit (Zeitstempel)
  sensor.kzw_diele_steckdose_gelb_laufzeit  Minuten seit Start (Dauer)
  sensor.kzw_diele_steckdose_gelb_restzeit  Minuten bis Ende (Dauer)

Zeiten sind in UTC gespeichert und werden von der Oberfläche in Lokalzeit
angezeigt. Laufzeit/Restzeit sind Dauer-Sensoren in Minuten; die Oberfläche
zeigt sie z. B. als "1 h 5 min". Wegen ihrer Einheit tauchen sie nicht im
Logbuch (Aktivität) auf und fluten es nicht.
"""

from __future__ import annotations

from datetime import datetime
import math
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import KurzzeitweckerConfigEntry
from .const import STATUS_LAEUFT, STATUS_OPTIONEN
from .entity import KurzzeitweckerEntity, SteckdosenEntity
from .manager import Wecker


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KurzzeitweckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    m = entry.runtime_data
    async_add_entities([MeldungSensor(m, entry), UebersichtSensor(m, entry)])
    # Entitäten einer Steckdose gehören zu ihrem Unterpunkt (config_subentry_id),
    # damit HA sie beim Löschen der Steckdose mit entfernt.
    for s in m.steckdosen.values():
        async_add_entities(
            [
                StatusSensor(m, entry, s),
                ZeitSensor(m, entry, s, "start", "Start", "mdi:clock-start"),
                ZeitSensor(m, entry, s, "ende", "Ende", "mdi:clock-end"),
                DauerSensor(m, entry, s, "laufzeit", "Laufzeit", "mdi:timer-sand"),
                DauerSensor(m, entry, s, "restzeit", "Restzeit", "mdi:timer-outline"),
            ],
            config_subentry_id=s.sid,
        )


# ---------------------------------------------------------------- zentral
class MeldungSensor(KurzzeitweckerEntity, SensorEntity):
    """Letzte Rückmeldung für den Nutzer."""

    _attr_icon = "mdi:message-text-outline"

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "meldung", "Meldung", "sensor")

    @property
    def native_value(self) -> str:
        return self.manager.meldung[:255]


class UebersichtSensor(KurzzeitweckerEntity, SensorEntity):
    """Anzahl laufender Wecker; Attribut "laufend" für Übersichtskarten."""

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
        jetzt = dt_util.utcnow()
        return {
            "steckdosen": {s.entity_id: s.name for s in m.steckdosen.values()},
            "laufend": [
                {
                    "name": w.name,
                    "steckdose": w.steckdose,
                    "start": dt_util.as_local(w.start).isoformat(),
                    "ende": dt_util.as_local(w.ende).isoformat(),
                    "restzeit_minuten": math.ceil(max((w.ende - jetzt).total_seconds(), 0) / 60),
                }
                for w in sorted(m.wecker.values(), key=lambda x: x.ende)
            ],
        }


# ---------------------------------------------------------------- je Steckdose
class _WeckerBasis(SteckdosenEntity, SensorEntity):
    @property
    def _wecker(self) -> Wecker | None:
        return self.manager.wecker.get(self.sid)


class StatusSensor(_WeckerBasis):
    """Zustand des Weckers (Auswahlwerte werden übersetzt angezeigt)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATUS_OPTIONEN
    _attr_translation_key = "status"

    def __init__(self, m, entry, s) -> None:
        super().__init__(m, entry, s, "status", "Status", "sensor")

    @property
    def native_value(self) -> str:
        return self.manager.status(self.sid)

    @property
    def icon(self) -> str:
        return "mdi:timer-play" if self.native_value == STATUS_LAEUFT else "mdi:timer-off-outline"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.steckdose
        return {"steckdose": s.entity_id if s else None, "eigene_dauer": self.manager.dauer_von(self.sid)}


class ZeitSensor(_WeckerBasis):
    """Start- oder Endzeitpunkt (Zeitstempel, Anzeige in Lokalzeit).

    Tipp fürs Dashboard: In einer Entitäten-Karte zeigt "format: relative"
    bzw. "format: total" die Zeit live (jede Sekunde) an.
    """

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, m, entry, s, art: str, name: str, icon: str) -> None:
        super().__init__(m, entry, s, art, name, "sensor")
        self._art = art
        self._attr_icon = icon

    @property
    def native_value(self) -> datetime | None:
        w = self._wecker
        return getattr(w, self._art) if w else None


class DauerSensor(_WeckerBasis):
    """Laufzeit bzw. Restzeit in Minuten (aktualisiert alle 30 s)."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_suggested_display_precision = 0

    def __init__(self, m, entry, s, art: str, name: str, icon: str) -> None:
        super().__init__(m, entry, s, art, name, "sensor")
        self._art = art
        self._attr_icon = icon

    @property
    def native_value(self) -> int | None:
        w = self._wecker
        if w is None:
            return None
        jetzt = dt_util.utcnow()
        if self._art == "laufzeit":
            return int(max((jetzt - w.start).total_seconds(), 0) // 60)
        # Restzeit auf volle Minuten aufrunden (0 erst ganz am Ende)
        return math.ceil(max((w.ende - jetzt).total_seconds(), 0) / 60)
