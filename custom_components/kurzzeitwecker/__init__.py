"""Kurzzeitwecker: Steckdosen für eine einstellbare Zeit einschalten.

Einrichtung über Einstellungen > Geräte & Dienste > Integration hinzufügen >
"Kurzzeitwecker". Steckdosen werden dort als Unterpunkte ("Steckdose
hinzufügen") gepflegt; jede Steckdose bekommt ein eigenes Gerät mit eigenem
Wecker. Schnellwahl-Zeiten und Benachrichtigungen stellt man unter
"Konfigurieren" ein.
"""

from __future__ import annotations

import logging

import probatio

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_MINUTEN,
    ATTR_STECKDOSE,
    CONF_KENNUNG,
    CONF_MELDEN_BEI,
    CONF_NAME,
    CONF_NOTIFY_AKTIONEN,
    CONF_NOTIFY_ENTITAETEN,
    CONF_SCHNELLWAHL,
    CONFIG_VERSION,
    DEFAULT_MELDEN_BEI,
    DEFAULT_SCHNELLWAHL,
    DOMAIN,
    MAX_MINUTEN,
    MIN_MINUTEN,
    PLATFORMS,
    SERVICE_BEENDEN,
    SERVICE_STARTEN,
    STORAGE_VERSION,
    SUBENTRY_STECKDOSE,
    VERSION,
)
from .kennung import neue_kennung
from .entity import haupt_geraet_info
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
SCHEMA_BEENDEN = probatio.Schema({probatio.Required(ATTR_STECKDOSE): cv.entity_id})

# Schlüssel der Entitäten je Steckdose (unique_id = <subentry_id>_<schluessel>).
# "start" gibt es zweimal (Sensor und Knopf); die Schnellwahl-Knöpfe
# (<minuten>_min) hängen an den Optionen und kommen getrennt dazu.
SCHLUESSEL_JE_STECKDOSE = (
    "status", "start", "ende", "laufzeit", "restzeit",   # Sensoren
    "stopp",                                             # Knopf (neben "start")
    "eigene_dauer",                                      # Eingabe
)


def _manager(hass: HomeAssistant) -> KurzzeitweckerManager:
    """Manager der (einzigen) geladenen Konfiguration."""
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        return entry.runtime_data
    raise ServiceValidationError("Der Kurzzeitwecker ist nicht eingerichtet.")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Dienste registrieren (einmalig, unabhängig von der Konfiguration)."""

    async def _starten(call: ServiceCall) -> None:
        await _manager(hass).async_starten_entitaet(
            call.data[ATTR_STECKDOSE], call.data[ATTR_MINUTEN]
        )

    async def _beenden(call: ServiceCall) -> None:
        await _manager(hass).async_beenden_entitaet(call.data[ATTR_STECKDOSE])

    hass.services.async_register(DOMAIN, SERVICE_STARTEN, _starten, schema=SCHEMA_STARTEN)
    hass.services.async_register(DOMAIN, SERVICE_BEENDEN, _beenden, schema=SCHEMA_BEENDEN)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: KurzzeitweckerConfigEntry) -> bool:
    """Umstieg von Kurzzeitwecker 2.x (Version 1) auf 3.x (Version 2).

    - Optionen: "Anzahl Wecker" entfällt, Schnellwahl und Benachrichtigung
      kommen mit Vorgaben dazu.
    - Steckdosen: bekommen eine feste Kennung für ihre Entitäts-IDs.
    Laufende Wecker übernimmt der Manager beim Laden aus dem Speicher; alte
    Entitäten räumt async_setup_entry weg.
    """
    if entry.version > CONFIG_VERSION:
        _LOGGER.error("Konfiguration stammt aus einer neueren Version (%s)", entry.version)
        return False
    if entry.version == 1:
        _LOGGER.info("Kurzzeitwecker: Umstieg der Konfiguration von 2.x auf %s", VERSION)
        vergeben: set[str] = set()
        for sub in entry.get_subentries_of_type(SUBENTRY_STECKDOSE):
            if sub.data.get(CONF_KENNUNG):
                vergeben.add(sub.data[CONF_KENNUNG])
                continue
            kennung = neue_kennung(sub.data[CONF_NAME], vergeben)
            vergeben.add(kennung)
            hass.config_entries.async_update_subentry(
                entry, sub, data={**sub.data, CONF_KENNUNG: kennung}
            )
            _LOGGER.info("Steckdose %s erhält Kennung %s", sub.data[CONF_NAME], kennung)
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_SCHNELLWAHL: list(DEFAULT_SCHNELLWAHL),
                CONF_MELDEN_BEI: list(DEFAULT_MELDEN_BEI),
                CONF_NOTIFY_AKTIONEN: [],
                CONF_NOTIFY_ENTITAETEN: [],
                # ntfy-Felder fehlen bewusst: der Manager nimmt dann die Vorgaben
            },
            version=CONFIG_VERSION,
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KurzzeitweckerConfigEntry) -> bool:
    """Konfiguration laden."""
    manager = KurzzeitweckerManager(hass, entry)
    await manager.async_laden()
    entry.runtime_data = manager

    # Zentrales Gerät "Kurzzeitwecker" vorab anlegen: Die Geräte der Steckdosen
    # verweisen über via_device_id (seit HA 2026.12, ersetzt via_device) darauf,
    # und die Plattformen werden in beliebiger Reihenfolge geladen.
    haupt = dr.async_get(hass).async_get_or_create_from_info(
        config_entry_id=entry.entry_id, device_info=haupt_geraet_info(entry)
    )
    manager.haupt_geraet_id = haupt.id

    # Entitäten entfernen, die es nicht mehr gibt (Version 2.x, abgewählte
    # Schnellwahl-Zeiten), sonst blieben sie als "nicht verfügbar" stehen.
    erwartet = {f"{entry.entry_id}_meldung", f"{entry.entry_id}_uebersicht"}
    for sid in manager.steckdosen:
        erwartet |= {f"{sid}_{k}" for k in SCHLUESSEL_JE_STECKDOSE}
        erwartet |= {f"{sid}_{mi}_min" for mi in manager.schnellwahl}
    registry = er.async_get(hass)
    for eintrag in er.async_entries_for_config_entry(registry, entry.entry_id):
        if eintrag.unique_id not in erwartet:
            _LOGGER.debug("Entferne veraltete Entität %s", eintrag.entity_id)
            registry.async_remove(eintrag.entity_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    # Änderungen an Optionen oder Steckdosen (Unterpunkte) -> neu laden
    entry.async_on_unload(entry.add_update_listener(_async_neu_laden))
    _LOGGER.info(
        "Kurzzeitwecker %s geladen: %s Steckdose(n) %s, Schnellwahl %s min, Benachrichtigung %s",
        VERSION,
        len(manager.steckdosen),
        {s.entity_id: s.name for s in manager.steckdosen.values()},
        manager.schnellwahl,
        [*manager.notify_aktionen, *manager.notify_entitaeten, *manager.ntfy_entitaeten] or "aus",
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
