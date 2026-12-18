"""Gemeinsame Basis aller Kurzzeitwecker-Entitäten."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, VERSION
from .manager import KurzzeitweckerManager


class KurzzeitweckerEntity(Entity):
    """Basis: gehört zum Gerät "Kurzzeitwecker" und folgt dem Manager."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        manager: KurzzeitweckerManager,
        entry: ConfigEntry,
        schluessel: str,
        name: str,
        domain: str,
    ) -> None:
        """schluessel bildet unique_id und entity_id, z. B. "wecker_1_start"."""
        self.manager = manager
        self._attr_unique_id = f"{entry.entry_id}_{schluessel}"
        self._attr_name = name
        # Feste, vorhersagbare Entitäts-IDs (für Dashboard-Karte und Doku)
        self.entity_id = f"{domain}.{DOMAIN}_{schluessel}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Kurzzeitwecker",
            manufacturer="Eigenbau",
            model="Kurzzeitwecker für Steckdosen",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Bei Änderungen im Manager neu zeichnen."""
        self.async_on_remove(self.manager.anmelden(self.async_write_ha_state))
