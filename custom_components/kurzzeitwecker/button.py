"""Knöpfe: Starten, ausgewählten Wecker beenden, je Wecker Stoppen."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    entitaeten: list[ButtonEntity] = [StartKnopf(m, entry), BeendenKnopf(m, entry)]
    entitaeten += [StoppKnopf(m, entry, nr) for nr in range(1, m.anzahl + 1)]
    async_add_entities(entitaeten)


class StartKnopf(KurzzeitweckerEntity, ButtonEntity):
    """Startet einen Wecker mit Auswahl und Dauer aus der Bedienung."""

    _attr_icon = "mdi:timer-play-outline"

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "starten", "Starten", "button")

    async def async_press(self) -> None:
        await self.manager.async_starten()


class BeendenKnopf(KurzzeitweckerEntity, ButtonEntity):
    """Beendet den in "Laufender Wecker" gewählten Wecker."""

    _attr_icon = "mdi:timer-stop-outline"

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "beenden", "Beenden", "button")

    async def async_press(self) -> None:
        await self.manager.async_beenden_auswahl()


class StoppKnopf(KurzzeitweckerEntity, ButtonEntity):
    """Stoppt genau einen Wecker."""

    _attr_icon = "mdi:stop-circle-outline"

    def __init__(self, m, entry, nr: int) -> None:
        super().__init__(m, entry, f"wecker_{nr}_stoppen", f"Wecker {nr} stoppen", "button")
        self.nr = nr

    @property
    def available(self) -> bool:
        return self.nr in self.manager.wecker

    async def async_press(self) -> None:
        await self.manager.async_beenden(self.nr, "gestoppt")
