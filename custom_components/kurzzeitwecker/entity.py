"""Gemeinsame Basis aller Kurzzeitwecker-Entitäten.

Es gibt zwei Arten von Geräten:
  - "Kurzzeitwecker" (eines je Integration): Meldung und Übersicht
  - je Steckdose ein eigenes Gerät, benannt nach dem verständlichen Namen,
    z. B. "Diele Steckdose Gelb", mit Status, Zeiten, Dauer und Knöpfen.
    Jede dieser Entitäten lässt sich einzeln überall im Dashboard verwenden.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, ENTITY_PRAEFIX, VERSION
from .manager import KurzzeitweckerManager, Steckdose


def haupt_geraet_info(entry: ConfigEntry) -> DeviceInfo:
    """Gerät "Kurzzeitwecker" (eines je Integration)."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Kurzzeitwecker",
        manufacturer="Eigenbau",
        model="Kurzzeitwecker für Steckdosen",
        sw_version=VERSION,
        entry_type=DeviceEntryType.SERVICE,
    )


class _Basis(Entity):
    """Neu zeichnen, sobald sich im Manager etwas ändert."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    manager: KurzzeitweckerManager

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.anmelden(self.async_write_ha_state))


class KurzzeitweckerEntity(_Basis):
    """Entität am zentralen Gerät "Kurzzeitwecker"."""

    def __init__(
        self,
        manager: KurzzeitweckerManager,
        entry: ConfigEntry,
        schluessel: str,
        name: str,
        domain: str,
    ) -> None:
        """schluessel bildet unique_id und entity_id, z. B. "meldung"."""
        self.manager = manager
        self._attr_unique_id = f"{entry.entry_id}_{schluessel}"
        self._attr_name = name
        # Feste, vorhersagbare Entitäts-ID (für Dashboard-Karten und Doku)
        self.entity_id = f"{domain}.{DOMAIN}_{schluessel}"
        self._attr_device_info = haupt_geraet_info(entry)


class SteckdosenEntity(_Basis):
    """Entität am Gerät einer Steckdose.

    Entitäts-ID: <domain>.kzw_<kennung>_<schluessel>, z. B.
    sensor.kzw_diele_steckdose_gelb_restzeit. Die Kennung wird beim Anlegen
    der Steckdose aus dem Namen gebildet und ändert sich bei Umbenennung
    nicht, damit Dashboard-Karten weiter funktionieren.
    """

    def __init__(
        self,
        manager: KurzzeitweckerManager,
        entry: ConfigEntry,
        steckdose: Steckdose,
        schluessel: str,
        name: str,
        domain: str,
    ) -> None:
        self.manager = manager
        self.sid = steckdose.sid
        self._attr_unique_id = f"{steckdose.sid}_{schluessel}"
        self._attr_name = name
        self.entity_id = f"{domain}.{ENTITY_PRAEFIX}_{steckdose.kennung}_{schluessel}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, steckdose.sid)},
            name=steckdose.name,
            manufacturer="Eigenbau",
            model=f"Kurzzeitwecker für {steckdose.entity_id}",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
            # Verweis auf das Gerät "Kurzzeitwecker" über dessen Geräte-ID
            # (via_device mit Kennung ist ab HA 2026.12 veraltet, Ende 2027.8)
            via_device_id=manager.haupt_geraet_id,
        )

    @property
    def steckdose(self) -> Steckdose | None:
        return self.manager.steckdosen.get(self.sid)
