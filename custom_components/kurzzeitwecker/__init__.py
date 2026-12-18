"""Kurzzeitwecker: Steckdosen für eine einstellbare Zeit einschalten.

Einrichtung über Einstellungen > Geräte & Dienste > Integration hinzufügen >
"Kurzzeitwecker". Steckdosen werden dort als Unterpunkte ("Steckdose
hinzufügen") gepflegt, die Anzahl der Wecker über "Konfigurieren".
"""

from __future__ import annotations

import logging
import re

import probatio

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_MINUTEN,
    ATTR_STECKDOSE,
    ATTR_WECKER,
    DOMAIN,
    MAX_ANZAHL,
    MAX_MINUTEN,
    MIN_MINUTEN,
    PLATFORMS,
    SERVICE_BEENDEN,
    SERVICE_STARTEN,
    STORAGE_VERSION,
    VERSION,
)
from .manager import KurzzeitweckerManager

_LOGGER = logging.getLogger(__package__)

type KurzzeitweckerConfigEntry = ConfigEntry[KurzzeitweckerManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SCHEMA_STARTEN = probatio.Schema(
    {
        probatio.Required(ATTR_STECKDOSE): cv.entity_id,
        probatio.Required(ATTR_MINUTEN): probatio.All(
            probatio.Coerce(int), probatio.Range(min=MIN_MINUTEN, max=MAX_MINUTEN)
        ),
    }
)
SCHEMA_BEENDEN = probatio.Schema(
    {
        probatio.Required(ATTR_WECKER): probatio.All(
            probatio.Coerce(int), probatio.Range(min=1, max=MAX_ANZAHL)
        ),
    }
)


def _manager(hass: HomeAssistant) -> KurzzeitweckerManager:
    """Manager der (einzigen) geladenen Konfiguration."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        return entry.runtime_data
    raise ServiceValidationError("Der Kurzzeitwecker ist nicht eingerichtet.")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dienste registrieren (einmalig, unabhängig von der Konfiguration)."""

    async def _starten(call: ServiceCall) -> ServiceResponse:
        nr = await _manager(hass).async_starten(
            call.data[ATTR_STECKDOSE], call.data[ATTR_MINUTEN]
        )
        return {"wecker": nr}

    async def _beenden(call: ServiceCall) -> None:
        await _manager(hass).async_beenden(call.data[ATTR_WECKER], "gestoppt (Dienst)")

    hass.services.async_register(
        DOMAIN, SERVICE_STARTEN, _starten, schema=SCHEMA_STARTEN,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(DOMAIN, SERVICE_BEENDEN, _beenden, schema=SCHEMA_BEENDEN)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KurzzeitweckerConfigEntry) -> bool:
    """Konfiguration laden."""
    manager = KurzzeitweckerManager(hass, entry)
    await manager.async_laden()
    entry.runtime_data = manager

    # Entitäten von Weckern entfernen, die es nach Verringern der Anzahl
    # nicht mehr gibt (sonst bleiben sie als "nicht verfügbar" stehen).
    registry = er.async_get(hass)
    muster = re.compile(rf"^{re.escape(entry.entry_id)}_wecker_(\d+)_")
    for eintrag in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (m := muster.match(eintrag.unique_id)) and int(m.group(1)) > manager.anzahl:
            _LOGGER.debug("Entferne Entität %s (Wecker %s > Anzahl %s)",
                          eintrag.entity_id, m.group(1), manager.anzahl)
            registry.async_remove(eintrag.entity_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Änderungen an Optionen oder Steckdosen (Unterpunkte) -> neu laden
    entry.async_on_unload(entry.add_update_listener(_async_neu_laden))
    _LOGGER.info(
        "Kurzzeitwecker %s geladen: %s Wecker, Steckdosen: %s",
        VERSION, manager.anzahl, manager.steckdosen,
    )
    return True


async def _async_neu_laden(hass: HomeAssistant, entry: KurzzeitweckerConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: KurzzeitweckerConfigEntry) -> bool:
    """Konfiguration entladen. Laufende Wecker bleiben im Speicher erhalten."""
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        entry.runtime_data.async_entladen()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: KurzzeitweckerConfigEntry) -> None:
    """Integration gelöscht: Speicherdatei entfernen."""
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
