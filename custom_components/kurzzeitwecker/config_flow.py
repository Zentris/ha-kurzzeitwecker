"""Einrichtung über die Oberfläche.

- Ersteinrichtung: erste Steckdose (vorbelegt mit
  switch.ts011f_steckdose_gelb / "Diele Steckdose Gelb").
- "Konfigurieren" (Optionen): Schnellwahl-Zeiten und Benachrichtigungen.
- Unterpunkte "Steckdose": hinzufügen, umbenennen/ändern (Zahnrad) und
  löschen (Menü) direkt auf der Seite der Integration. Jede Steckdose wird
  ein eigenes Gerät mit eigenem Wecker.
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
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_KENNUNG,
    CONF_MELDEN_BEI,
    CONF_NAME,
    CONF_NOTIFY_AKTIONEN,
    CONF_NOTIFY_ENTITAETEN,
    CONF_NTFY_ENTITAETEN,
    CONF_NTFY_PRIORITAET,
    CONF_NTFY_TAGS_ENDE,
    CONF_NTFY_TAGS_START,
    CONF_SCHNELLWAHL,
    CONF_STECKDOSE,
    CONFIG_VERSION,
    DEFAULT_MELDEN_BEI,
    DEFAULT_NTFY_PRIORITAET,
    DEFAULT_NTFY_TAGS_ENDE,
    DEFAULT_NTFY_TAGS_START,
    DEFAULT_SCHNELLWAHL,
    DEFAULT_STECKDOSE,
    DEFAULT_STECKDOSE_NAME,
    DOMAIN,
    ERLAUBTE_DOMAENEN,
    MAX_MINUTEN,
    MAX_SCHNELLWAHL,
    MELDEN_ENDE,
    MELDEN_START,
    MIN_MINUTEN,
    SUBENTRY_STECKDOSE,
)
from .kennung import neue_kennung

STECKDOSEN_SELECTOR = EntitySelector(EntitySelectorConfig(domain=ERLAUBTE_DOMAENEN))

# Vorschläge für die Schnellwahl; eigene Werte (Minuten) sind erlaubt
SCHNELLWAHL_VORSCHLAEGE = [1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240]

# Vorschläge für ntfy-Tags (Emoji-Kurznamen, siehe docs.ntfy.sh/emojis);
# eigene Tags (auch freie Wörter) sind erlaubt
NTFY_TAG_VORSCHLAEGE = [
    "electric_plug", "hourglass_flowing_sand", "alarm_clock", "timer_clock",
    "arrow_forward", "white_check_mark", "stop_sign", "warning", "bell",
    "coffee", "house", "zzz",
]

# Benachrichtigungs-Aktionen, die keine "echten" Empfänger sind
NOTIFY_AUSGENOMMEN = {"send_message", "persistent_notification", "notify"}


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
    if eintrag is not None:
        for sub in eintrag.get_subentries_of_type(SUBENTRY_STECKDOSE):
            if sub.subentry_id == eigene_subentry_id:
                continue
            if sub.data[CONF_STECKDOSE] == steckdose:
                fehler[CONF_STECKDOSE] = "steckdose_doppelt"
            if sub.data[CONF_NAME].strip().casefold() == name.casefold():
                fehler[CONF_NAME] = "name_doppelt"
    return fehler


def _vergebene_kennungen(eintrag: ConfigEntry | None) -> set[str]:
    if eintrag is None:
        return set()
    return {
        sub.data[CONF_KENNUNG]
        for sub in eintrag.get_subentries_of_type(SUBENTRY_STECKDOSE)
        if sub.data.get(CONF_KENNUNG)
    }


class KurzzeitweckerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ersteinrichtung."""

    VERSION = CONFIG_VERSION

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
                        "data": {
                            CONF_STECKDOSE: steckdose,
                            CONF_NAME: name,
                            CONF_KENNUNG: neue_kennung(name, ()),
                        },
                        "unique_id": steckdose,
                    }
                )
            if not fehler:
                return self.async_create_entry(
                    title="Kurzzeitwecker",
                    data={},
                    options={
                        CONF_SCHNELLWAHL: list(DEFAULT_SCHNELLWAHL),
                        CONF_MELDEN_BEI: list(DEFAULT_MELDEN_BEI),
                        CONF_NOTIFY_AKTIONEN: [],
                        CONF_NOTIFY_ENTITAETEN: [],
                        CONF_NTFY_ENTITAETEN: [],
                        CONF_NTFY_TAGS_START: list(DEFAULT_NTFY_TAGS_START),
                        CONF_NTFY_TAGS_ENDE: list(DEFAULT_NTFY_TAGS_ENDE),
                        CONF_NTFY_PRIORITAET: DEFAULT_NTFY_PRIORITAET,
                    },
                    subentries=subentries,
                )

        vorschlag = user_input or {
            CONF_STECKDOSE: DEFAULT_STECKDOSE,
            CONF_NAME: DEFAULT_STECKDOSE_NAME,
        }
        schema = probatio.Schema(
            {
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
    """Schnellwahl-Zeiten und Benachrichtigungen."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        fehler: dict[str, str] = {}
        if user_input is not None:
            # Schnellwahl: Texte -> ganze Minuten, prüfen, sortieren
            try:
                minuten = sorted({int(str(x).strip()) for x in user_input.get(CONF_SCHNELLWAHL, [])})
            except ValueError:
                minuten = []
                fehler[CONF_SCHNELLWAHL] = "schnellwahl_ungueltig"
            if not fehler and any(not MIN_MINUTEN <= x <= MAX_MINUTEN for x in minuten):
                fehler[CONF_SCHNELLWAHL] = "schnellwahl_ungueltig"
            elif len(minuten) > MAX_SCHNELLWAHL:
                fehler[CONF_SCHNELLWAHL] = "schnellwahl_zu_viele"
            # ntfy-Tags: Leerzeichen am Rand weg, keine Kommas (ntfy trennt damit)
            tags: dict[str, list[str]] = {}
            for feld in (CONF_NTFY_TAGS_START, CONF_NTFY_TAGS_ENDE):
                liste = [str(t).strip() for t in user_input.get(feld, []) if str(t).strip()]
                if any("," in t for t in liste):
                    fehler[feld] = "tag_komma"
                tags[feld] = list(dict.fromkeys(liste))   # doppelte entfernen, Reihenfolge bleibt
            if not fehler:
                return self.async_create_entry(
                    data={
                        CONF_SCHNELLWAHL: minuten,
                        CONF_MELDEN_BEI: list(user_input.get(CONF_MELDEN_BEI, [])),
                        CONF_NOTIFY_AKTIONEN: list(user_input.get(CONF_NOTIFY_AKTIONEN, [])),
                        CONF_NOTIFY_ENTITAETEN: list(user_input.get(CONF_NOTIFY_ENTITAETEN, [])),
                        CONF_NTFY_ENTITAETEN: list(user_input.get(CONF_NTFY_ENTITAETEN, [])),
                        **tags,
                        CONF_NTFY_PRIORITAET: str(
                            user_input.get(CONF_NTFY_PRIORITAET, DEFAULT_NTFY_PRIORITAET)
                        ),
                    }
                )

        opt = user_input or self.config_entry.options
        tags_start = list(opt.get(CONF_NTFY_TAGS_START, DEFAULT_NTFY_TAGS_START))
        tags_ende = list(opt.get(CONF_NTFY_TAGS_ENDE, DEFAULT_NTFY_TAGS_ENDE))
        # Alle vorhandenen Benachrichtigungs-Aktionen (z. B. WhatsApp, Handy-App)
        aktionen = sorted(
            f"notify.{dienst}"
            for dienst in self.hass.services.async_services_for_domain("notify")
            if dienst not in NOTIFY_AUSGENOMMEN
        )
        gewaehlt_aktionen = list(opt.get(CONF_NOTIFY_AKTIONEN, []))
        schnellwahl = [str(x) for x in opt.get(CONF_SCHNELLWAHL, DEFAULT_SCHNELLWAHL)]
        vorschlaege = sorted({*map(str, SCHNELLWAHL_VORSCHLAEGE), *schnellwahl}, key=lambda t: (len(t), t))

        schema = probatio.Schema(
            {
                probatio.Optional(CONF_SCHNELLWAHL, default=schnellwahl): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=v, label=f"{v} min") for v in vorschlaege],
                        multiple=True,
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                        sort=False,
                    )
                ),
                probatio.Optional(
                    CONF_MELDEN_BEI, default=list(opt.get(CONF_MELDEN_BEI, DEFAULT_MELDEN_BEI))
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=[MELDEN_START, MELDEN_ENDE],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                        translation_key=CONF_MELDEN_BEI,
                    )
                ),
                probatio.Optional(CONF_NOTIFY_AKTIONEN, default=gewaehlt_aktionen): SelectSelector(
                    SelectSelectorConfig(
                        options=sorted({*aktionen, *gewaehlt_aktionen}),
                        multiple=True,
                        custom_value=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                probatio.Optional(
                    CONF_NOTIFY_ENTITAETEN, default=list(opt.get(CONF_NOTIFY_ENTITAETEN, []))
                ): EntitySelector(EntitySelectorConfig(domain="notify", multiple=True)),
                # ---- ntfy: Themen, Tags und Priorität
                probatio.Optional(
                    CONF_NTFY_ENTITAETEN, default=list(opt.get(CONF_NTFY_ENTITAETEN, []))
                ): EntitySelector(
                    EntitySelectorConfig(domain="notify", integration="ntfy", multiple=True)
                ),
                probatio.Optional(
                    CONF_NTFY_TAGS_START, default=tags_start
                ): self._tag_selector(tags_start),
                probatio.Optional(
                    CONF_NTFY_TAGS_ENDE, default=tags_ende
                ): self._tag_selector(tags_ende),
                probatio.Optional(
                    CONF_NTFY_PRIORITAET,
                    default=str(opt.get(CONF_NTFY_PRIORITAET, DEFAULT_NTFY_PRIORITAET)),
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=["5", "4", "3", "2", "1"],
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key=CONF_NTFY_PRIORITAET,
                        sort=False,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=fehler)

    @staticmethod
    def _tag_selector(gewaehlt: list[str]) -> SelectSelector:
        """Mehrfachauswahl mit Vorschlägen; eigene Tags eintippen und Enter."""
        return SelectSelector(
            SelectSelectorConfig(
                options=list(dict.fromkeys([*gewaehlt, *NTFY_TAG_VORSCHLAEGE])),
                multiple=True,
                custom_value=True,
                mode=SelectSelectorMode.DROPDOWN,
                sort=False,
            )
        )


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
                    data={
                        CONF_STECKDOSE: steckdose,
                        CONF_NAME: name,
                        CONF_KENNUNG: neue_kennung(name, _vergebene_kennungen(eintrag)),
                    },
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
            manager = getattr(eintrag, "runtime_data", None)
            if (
                steckdose != sub.data[CONF_STECKDOSE]
                and manager is not None
                and sub.subentry_id in manager.wecker
            ):
                fehler[CONF_STECKDOSE] = "wecker_laeuft"
            if not fehler:
                return self.async_update_and_abort(
                    eintrag,
                    sub,
                    title=name,
                    # Kennung bleibt, damit die Entitäts-IDs gleich bleiben
                    data={**sub.data, CONF_STECKDOSE: steckdose, CONF_NAME: name},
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
