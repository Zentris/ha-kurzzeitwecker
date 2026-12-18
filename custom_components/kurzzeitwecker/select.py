"""Auswahllisten: freie Steckdose (Starten) und laufender Wecker (Beenden)."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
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
    async_add_entities([SteckdosenAuswahl(m, entry), WeckerAuswahl(m, entry)])


class SteckdosenAuswahl(KurzzeitweckerEntity, SelectEntity):
    """Nur Steckdosen, die gerade nicht laufen."""

    _attr_icon = "mdi:power-socket-de"

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "steckdose", "Steckdose", "select")

    @property
    def options(self) -> list[str]:
        return self.manager.auswahl_optionen()

    @property
    def current_option(self) -> str:
        return self.manager.aktuelle_auswahl()

    async def async_select_option(self, option: str) -> None:
        await self.manager.async_waehle(option)


class WeckerAuswahl(KurzzeitweckerEntity, SelectEntity):
    """Laufende Wecker, für den Knopf "Beenden"."""

    _attr_icon = "mdi:timer-cog-outline"

    def __init__(self, m, entry) -> None:
        super().__init__(m, entry, "laufender_wecker", "Laufender Wecker", "select")

    @property
    def options(self) -> list[str]:
        return self.manager.beenden_optionen()

    @property
    def current_option(self) -> str:
        return self.manager.aktuelle_beenden_auswahl()

    async def async_select_option(self, option: str) -> None:
        self.manager.waehle_beenden(option)
