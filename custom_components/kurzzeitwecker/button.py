"""Knöpfe je Steckdose.

  button.kzw_<kennung>_start        startet mit der "Eigenen Dauer"
  button.kzw_<kennung>_stopp        beendet den Wecker, Steckdose aus
  button.kzw_<kennung>_5_min        Schnellwahl: sofort 5 Minuten
  button.kzw_<kennung>_10_min       … (Liste unter "Konfigurieren" änderbar)

Läuft der Wecker schon, stellt ein Start- oder Schnellwahl-Knopf ihn auf die
neue Dauer um (ab jetzt gerechnet).
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import KurzzeitweckerConfigEntry
from .entity import SteckdosenEntity
from .manager import dauer_lesbar


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KurzzeitweckerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    m = entry.runtime_data
    for s in m.steckdosen.values():
        knoepfe: list[ButtonEntity] = [StartKnopf(m, entry, s), StoppKnopf(m, entry, s)]
        knoepfe += [SchnellwahlKnopf(m, entry, s, minuten) for minuten in m.schnellwahl]
        async_add_entities(knoepfe, config_subentry_id=s.sid)


class StartKnopf(SteckdosenEntity, ButtonEntity):
    """Startet den Wecker mit der eingestellten "Eigenen Dauer"."""

    _attr_icon = "mdi:play-circle-outline"

    def __init__(self, m, entry, s) -> None:
        super().__init__(m, entry, s, "start", "Start", "button")

    async def async_press(self) -> None:
        await self.manager.async_starten(self.sid)


class StoppKnopf(SteckdosenEntity, ButtonEntity):
    """Beendet den Wecker und schaltet die Steckdose aus."""

    _attr_icon = "mdi:stop-circle-outline"

    def __init__(self, m, entry, s) -> None:
        super().__init__(m, entry, s, "stopp", "Stopp", "button")

    async def async_press(self) -> None:
        await self.manager.async_stoppen(self.sid)


class SchnellwahlKnopf(SteckdosenEntity, ButtonEntity):
    """Startet sofort mit einer festen Dauer (z. B. 15 Minuten)."""

    _attr_icon = "mdi:timer-outline"

    def __init__(self, m, entry, s, minuten: int) -> None:
        # Name z. B. "15 min" bzw. "1 h"; ID immer in Minuten: …_60_min
        super().__init__(m, entry, s, f"{minuten}_min", dauer_lesbar(minuten), "button")
        self.minuten = minuten

    async def async_press(self) -> None:
        await self.manager.async_starten(self.sid, self.minuten)
