"""Einrichtung über die Oberfläche.

- Ersteinrichtung: Anzahl der Wecker und erste Steckdose (vorbelegt mit
  switch.ts011f_steckdose_gelb / "Diele Steckdose Gelb").
- "Konfigurieren" (Optionen): Anzahl der Wecker ändern.
- Unterpunkte "Steckdose": hinzufügen, umbenennen/ändern (Zahnrad) und
  löschen (Menü) direkt auf der Seite der Integration.
"""

from __future__ import annotations

from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)

from .const import (
    CONF_ANZAHL,
    CONF_NAME,
    CONF_STECKDOSE,
    DEFAULT_ANZAHL,
    DEFAULT_STECKDOSE,
    DEFAULT_STECKDOSE_NAME,
    DOMAIN,
    ERLAUBTE_DOMAENEN,
    MAX_ANZAHL,
    MIN_ANZAHL,
    SUBENTRY_STECKDOSE,
)

ANZAHL_SELECTOR = NumberSelector(
    NumberSelectorConfig(min=MIN_ANZAHL, max=MAX_ANZAHL, step=1, mode=NumberSelectorMode.BOX)
)
STECKDOSEN_SELECTOR = EntitySelector(EntitySelectorConfig(domain=ERLAUBTE_DOMAENEN))


def _pruefe_steckdose(
    eintrag: ConfigEntry | None,
    steckdose: str,
    name: str,
    eigene_subentry_id: str | None = None,
) -> dict[str, str]:
    """Eingaben prüfen; liefert Fehler je Feld (Schlüssel aus den Übersetzungen)."""
    fehler: dict[str, str] = {}
    name = name.strip()
    if not name:
        fehler[CONF_NAME] = "name_leer"
    elif name.startswith("–"):
        fehler[CONF_NAME] = "name_strich"
    if eintrag is not None:
        for sub in eintrag.get_subentries_of_type(SUBENTRY_STECKDOSE):
            if sub.subentry_id == eigene_subentry_id:
                continue
            if sub.data[CONF_STECKDOSE] == steckdose:
                fehler[CONF_STECKDOSE] = "steckdose_doppelt"
            if sub.data[CONF_NAME].strip().casefold() == name.casefold():
                fehler[CONF_NAME] = "name_doppelt"
    return fehler


class KurzzeitweckerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ersteinrichtung."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            steckdose = user_input.get(CONF_STECKDOSE)
            name = str(user_input.get(CONF_NAME, "")).strip()
            subentries = []
            if steckdose:
                fehler = _pruefe_steckdose(None, steckdose, name)
                subentries.append(
                    {
                        "subentry_type": SUBENTRY_STECKDOSE,
                        "title": name,
                        "data": {CONF_STECKDOSE: steckdose, CONF_NAME: name},
                        "unique_id": steckdose,
                    }
                )
            if not fehler:
                return self.async_create_entry(
                    title="Kurzzeitwecker",
                    data={},
                    options={CONF_ANZAHL: int(user_input[CONF_ANZAHL])},
                    subentries=subentries,
                )

        vorschlag = user_input or {
            CONF_ANZAHL: DEFAULT_ANZAHL,
            CONF_STECKDOSE: DEFAULT_STECKDOSE,
            CONF_NAME: DEFAULT_STECKDOSE_NAME,
        }
        schema = probatio.Schema(
            {
                probatio.Required(CONF_ANZAHL, default=vorschlag.get(CONF_ANZAHL, DEFAULT_ANZAHL)): ANZAHL_SELECTOR,
                probatio.Optional(CONF_STECKDOSE, description={"suggested_value": vorschlag.get(CONF_STECKDOSE)}): STECKDOSEN_SELECTOR,
                probatio.Optional(CONF_NAME, description={"suggested_value": vorschlag.get(CONF_NAME)}): TextSelector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=fehler)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return KurzzeitweckerOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_STECKDOSE: SteckdoseSubentryFlow}


class KurzzeitweckerOptionsFlow(OptionsFlow):
    """Anzahl der Wecker ändern."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            anzahl = int(user_input[CONF_ANZAHL])
            manager = getattr(self.config_entry, "runtime_data", None)
            laufend = sorted(manager.wecker) if manager is not None else []
            if laufend and max(laufend) > anzahl:
                fehler[CONF_ANZAHL] = "wecker_laeuft"
            else:
                return self.async_create_entry(data={CONF_ANZAHL: anzahl})
        aktuell = self.config_entry.options.get(CONF_ANZAHL, DEFAULT_ANZAHL)
        schema = probatio.Schema({probatio.Required(CONF_ANZAHL, default=aktuell): ANZAHL_SELECTOR})
        return self.async_show_form(step_id="init", data_schema=schema, errors=fehler)


class SteckdoseSubentryFlow(ConfigSubentryFlow):
    """Steckdose hinzufügen bzw. ändern."""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        eintrag = self._get_entry()
        fehler: dict[str, str] = {}
        if user_input is not None:
            steckdose = user_input[CONF_STECKDOSE]
            name = str(user_input[CONF_NAME]).strip()
            fehler = _pruefe_steckdose(eintrag, steckdose, name)
            if not fehler:
                return self.async_create_entry(
                    title=name,
                    data={CONF_STECKDOSE: steckdose, CONF_NAME: name},
                    unique_id=steckdose,
                )
        return self.async_show_form(
            step_id="user", data_schema=self._schema(user_input or {}), errors=fehler
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        eintrag = self._get_entry()
        sub = self._get_reconfigure_subentry()
        fehler: dict[str, str] = {}
        if user_input is not None:
            steckdose = user_input[CONF_STECKDOSE]
            name = str(user_input[CONF_NAME]).strip()
            fehler = _pruefe_steckdose(eintrag, steckdose, name, sub.subentry_id)
            if not fehler:
                return self.async_update_and_abort(
                    eintrag,
                    sub,
                    title=name,
                    data={CONF_STECKDOSE: steckdose, CONF_NAME: name},
                    unique_id=steckdose,
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self._schema(user_input or dict(sub.data)),
            errors=fehler,
        )

    @staticmethod
    def _schema(vorschlag: dict[str, Any]) -> probatio.Schema:
        return probatio.Schema(
            {
                probatio.Required(CONF_STECKDOSE, description={"suggested_value": vorschlag.get(CONF_STECKDOSE)}): STECKDOSEN_SELECTOR,
                probatio.Required(CONF_NAME, description={"suggested_value": vorschlag.get(CONF_NAME)}): TextSelector(),
            }
        )
