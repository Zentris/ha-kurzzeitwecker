"""Eingaben für die Dauer: Stunden und Minuten."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KurzzeitweckerConfigEntry
from .entity import KurzzeitweckerEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KurzzeitweckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    m = entry.runtime_data
    async_add_entities([
        DauerEingabe(m, entry, "stunden", "Stunden", 12, UnitOfTime.HOURS, "mdi:clock-time-four-outline"),
        DauerEingabe(m, entry, "minuten", "Minuten", 59, UnitOfTime.MINUTES, "mdi:clock-time-two-outline"),
    ])


class DauerEingabe(KurzzeitweckerEntity, NumberEntity):
    """Regler; der Wert wird im Speicher des Managers gehalten."""

    _attr_native_min_value = 0
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, m, entry, schluessel, name, maximum, einheit, icon) -> None:
        super().__init__(m, entry, schluessel, name, "number")
        self._schluessel = schluessel
        self._attr_native_max_value = maximum
        self._attr_native_unit_of_measurement = einheit
        self._attr_icon = icon

    @property
    def native_value(self) -> float:
        return getattr(self.manager, self._schluessel)

    async def async_set_native_value(self, value: float) -> None:
        await self.manager.async_setze_dauer(**{self._schluessel: int(value)})
