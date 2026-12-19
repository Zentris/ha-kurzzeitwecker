"""Eingabe der "Eigenen Dauer" je Steckdose (1 bis 720 Minuten).

  number.kzw_<kennung>_eigene_dauer

Der Wert bleibt gespeichert und gilt für den Start-Knopf. Die Schnellwahl-
Knöpfe verwenden ihre feste Dauer.
"""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KurzzeitweckerConfigEntry
from .const import MAX_MINUTEN, MIN_MINUTEN
from .entity import SteckdosenEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KurzzeitweckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    m = entry.runtime_data
    for s in m.steckdosen.values():
        async_add_entities([EigeneDauer(m, entry, s)], config_subentry_id=s.sid)


class EigeneDauer(SteckdosenEntity, NumberEntity):
    """Eingabefeld in Minuten; der Wert liegt im Speicher des Managers."""

    _attr_icon = "mdi:timer-edit-outline"
    _attr_native_min_value = MIN_MINUTEN
    _attr_native_max_value = MAX_MINUTEN
    _attr_native_step = 1
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, m, entry, s) -> None:
        super().__init__(m, entry, s, "eigene_dauer", "Eigene Dauer", "number")

    @property
    def native_value(self) -> float:
        return self.manager.dauer_von(self.sid)

    async def async_set_native_value(self, value: float) -> None:
        await self.manager.async_setze_dauer(self.sid, int(value))
