"""Kernlogik des Kurzzeitweckers.

Der Manager hält den gesamten Zustand (laufende Wecker, Eingaben der
Bedienung, letzte Meldung) und speichert ihn in .storage, damit laufende
Wecker einen Neustart von Home Assistant überstehen. Die Entitäten lesen
nur aus dem Manager und melden sich als "Zuhörer" an, um bei Änderungen
neu gezeichnet zu werden.

Begriffe:
  Steckdose  eine schaltbare Entität (meist switch.*) mit verständlichem Namen
  Wecker     ein Platz ("Slot") 1 … anzahl, der eine Steckdose für eine
             bestimmte Zeit eingeschaltet hält
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import (
    CALLBACK_TYPE,
    Event,
    EventStateChangedData,
    HomeAssistant,
    callback,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ANZEIGE_INTERVALL_S,
    CONF_ANZAHL,
    CONF_NAME,
    CONF_STECKDOSE,
    DEFAULT_ANZAHL,
    DOMAIN,
    HAND_AUS_VERZOEGERUNG_S,
    MAX_MINUTEN,
    MIN_MINUTEN,
    OPT_ALLE_BELEGT,
    OPT_KEIN_WECKER,
    OPT_KEINE_FREI,
    OPT_KEINE_STECKDOSE,
    START_VERZOEGERUNG_S,
    STORAGE_VERSION,
    SUBENTRY_STECKDOSE,
)

_LOGGER = logging.getLogger(__package__)


@dataclass
class Wecker:
    """Ein laufender Wecker."""

    steckdose: str      # Entitäts-ID
    start: datetime     # UTC
    ende: datetime      # UTC

    def als_dict(self) -> dict[str, str]:
        """Für den Speicher."""
        return {
            "steckdose": self.steckdose,
            "start": self.start.isoformat(),
            "ende": self.ende.isoformat(),
        }

    @classmethod
    def aus_dict(cls, daten: dict[str, Any]) -> Wecker | None:
        """Aus dem Speicher lesen; fehlerhafte Einträge werden verworfen."""
        try:
            start = dt_util.parse_datetime(daten["start"])
            ende = dt_util.parse_datetime(daten["ende"])
            if start is None or ende is None:
                return None
            return cls(str(daten["steckdose"]), start, ende)
        except (KeyError, TypeError, ValueError):
            return None


def dauer_text(sekunden: float) -> str:
    """Sekunden als "h:mm h", z. B. 3900 -> "1:05 h"."""
    sek = max(int(sekunden), 0)
    return f"{sek // 3600}:{(sek % 3600) // 60:02d} h"


class KurzzeitweckerManager:
    """Verwaltet alle Wecker einer Konfiguration."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        # Anzahl: Optionen haben Vorrang vor den Daten der Ersteinrichtung
        self.anzahl: int = int(
            entry.options.get(CONF_ANZAHL, entry.data.get(CONF_ANZAHL, DEFAULT_ANZAHL))
        )
        # Mapping Entität -> verständlicher Name (aus den Unterpunkten "Steckdose")
        self.steckdosen: dict[str, str] = {
            sub.data[CONF_STECKDOSE]: sub.data[CONF_NAME]
            for sub in entry.get_subentries_of_type(SUBENTRY_STECKDOSE)
        }
        self.wecker: dict[int, Wecker] = {}
        self.stunden: int = 0
        self.minuten: int = 30
        self.auswahl: str | None = None          # Name in der Bedienliste
        self.auswahl_beenden: str | None = None  # Eintrag "Wecker beenden"
        self.meldung: str = "Bereit."
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._zuhoerer: set[Callable[[], None]] = set()
        self._unsub_ende: dict[int, CALLBACK_TYPE] = {}
        self._unsub_hand_aus: dict[int, CALLBACK_TYPE] = {}
        self._unsub_zustand: CALLBACK_TYPE | None = None
        self._unsub_anzeige: CALLBACK_TYPE | None = None
        self._unsub_start: list[CALLBACK_TYPE] = []

    # ------------------------------------------------------------------ Start
    async def async_laden(self) -> None:
        """Gespeicherten Zustand laden und laufende Wecker fortsetzen."""
        daten = await self._store.async_load() or {}
        self.stunden = int(daten.get("stunden", self.stunden))
        self.minuten = int(daten.get("minuten", self.minuten))
        self.auswahl = daten.get("auswahl")
        for nr_text, wdaten in (daten.get("wecker") or {}).items():
            w = Wecker.aus_dict(wdaten)
            if w is None or not str(nr_text).isdigit():
                _LOGGER.warning("Ungültiger Eintrag im Speicher verworfen: %s", wdaten)
                continue
            self.wecker[int(nr_text)] = w

        jetzt = dt_util.utcnow()
        for nr, w in self.wecker.items():
            if w.ende > jetzt:
                self._plane_ende(nr)
                _LOGGER.info(
                    "Wecker %s (%s) läuft nach dem Laden weiter bis %s",
                    nr, w.steckdose, dt_util.as_local(w.ende).strftime("%d.%m.%Y %H:%M:%S"),
                )
        self._verfolge_steckdosen()
        self._anzeige_takt()

        # Nach dem Start von HA (und START_VERZOEGERUNG_S) aufräumen: Wecker,
        # die abgelaufen sind, beenden; Wecker, deren Steckdose aus ist, freigeben.
        @callback
        def _gestartet(_hass: HomeAssistant) -> None:
            self._unsub_start.append(
                async_call_later(self.hass, START_VERZOEGERUNG_S, self._aufraeumen)
            )

        self._unsub_start.append(async_at_started(self.hass, _gestartet))

    async def _aufraeumen(self, _jetzt: datetime) -> None:
        """Prüfung nach dem Start."""
        jetzt = dt_util.utcnow()
        for nr, w in list(self.wecker.items()):
            zustand = self.hass.states.get(w.steckdose)
            if w.ende <= jetzt:
                _LOGGER.warning(
                    "Wecker %s (%s) ist während des Neustarts abgelaufen und wird beendet",
                    nr, w.steckdose,
                )
                await self.async_beenden(nr, "während Neustart abgelaufen")
            elif zustand is not None and zustand.state == STATE_OFF:
                _LOGGER.warning(
                    "Wecker %s (%s): Steckdose ist nach dem Start aus, Wecker wird beendet",
                    nr, w.steckdose,
                )
                await self.async_beenden(nr, "nach Neustart aus", ausschalten=False)
            else:
                _LOGGER.debug("Wecker %s nach Start in Ordnung (%s)", nr, w.steckdose)

    @callback
    def async_entladen(self) -> None:
        """Alle Zeitgeber und Abos lösen (beim Entladen/Neuladen)."""
        for unsub in [
            *self._unsub_ende.values(),
            *self._unsub_hand_aus.values(),
            *self._unsub_start,
        ]:
            unsub()
        self._unsub_ende.clear()
        self._unsub_hand_aus.clear()
        self._unsub_start.clear()
        if self._unsub_zustand:
            self._unsub_zustand()
            self._unsub_zustand = None
        if self._unsub_anzeige:
            self._unsub_anzeige()
            self._unsub_anzeige = None

    # ------------------------------------------------------------- Zuhörer
    @callback
    def anmelden(self, rueckruf: Callable[[], None]) -> Callable[[], None]:
        """Entität für Änderungen anmelden; liefert die Abmeldung zurück."""
        self._zuhoerer.add(rueckruf)
        return lambda: self._zuhoerer.discard(rueckruf)

    @callback
    def _benachrichtigen(self) -> None:
        for rueckruf in list(self._zuhoerer):
            rueckruf()

    # ------------------------------------------------------------ Abfragen
    def name_von(self, steckdose: str) -> str:
        """Verständlicher Name; Ersatz: HA-Name bzw. Entitäts-ID."""
        if steckdose in self.steckdosen:
            return self.steckdosen[steckdose]
        zustand = self.hass.states.get(steckdose)
        return zustand.name if zustand else steckdose

    def belegte_steckdosen(self) -> set[str]:
        return {w.steckdose for w in self.wecker.values()}

    def freier_wecker(self) -> int | None:
        """Erster freier Wecker im nutzbaren Bereich 1 … anzahl."""
        for nr in range(1, self.anzahl + 1):
            if nr not in self.wecker:
                return nr
        return None

    def auswahl_optionen(self) -> list[str]:
        """Bedienliste: nur Steckdosen, die gerade nicht laufen."""
        if not self.steckdosen:
            return [OPT_KEINE_STECKDOSE]
        if self.freier_wecker() is None:
            return [OPT_ALLE_BELEGT]
        belegt = self.belegte_steckdosen()
        frei = sorted(n for e, n in self.steckdosen.items() if e not in belegt)
        return frei or [OPT_KEINE_FREI]

    def aktuelle_auswahl(self) -> str:
        optionen = self.auswahl_optionen()
        return self.auswahl if self.auswahl in optionen else optionen[0]

    def beenden_optionen(self) -> list[str]:
        """Liste der laufenden Wecker für "Wecker beenden"."""
        if not self.wecker:
            return [OPT_KEIN_WECKER]
        return [
            f"Wecker {nr}: {self.name_von(w.steckdose)} (bis {dt_util.as_local(w.ende).strftime('%H:%M')})"
            for nr, w in sorted(self.wecker.items())
        ]

    def aktuelle_beenden_auswahl(self) -> str:
        optionen = self.beenden_optionen()
        return self.auswahl_beenden if self.auswahl_beenden in optionen else optionen[0]

    # ---------------------------------------------------------- Eingaben
    async def async_setze_dauer(self, stunden: int | None = None, minuten: int | None = None) -> None:
        if stunden is not None:
            self.stunden = stunden
        if minuten is not None:
            self.minuten = minuten
        await self._speichern()
        self._benachrichtigen()

    async def async_waehle(self, option: str) -> None:
        self.auswahl = option
        await self._speichern()
        self._benachrichtigen()

    @callback
    def waehle_beenden(self, option: str) -> None:
        self.auswahl_beenden = option
        self._benachrichtigen()

    # ---------------------------------------------------------- Starten
    async def async_starten(self, steckdose: str | None = None, minuten: int | None = None) -> int:
        """Wecker starten. Ohne Angaben gelten Bedienliste und Dauer-Eingaben.

        Liefert die Nummer des belegten Weckers. Ungültige Eingaben führen zu
        einer Meldung und einem ServiceValidationError (erscheint in der
        Oberfläche als Hinweis).
        """
        if steckdose is None:
            name = self.aktuelle_auswahl()
            steckdose = next((e for e, n in self.steckdosen.items() if n == name), None)
            if steckdose is None:
                self._abgelehnt("Bitte zuerst eine Steckdose auswählen.", f"Auswahl '{name}'")
        if steckdose not in self.steckdosen:
            self._abgelehnt(f"{steckdose} ist keine eingerichtete Steckdose.")
        name = self.name_von(steckdose)
        dauer = minuten if minuten is not None else self.stunden * 60 + self.minuten
        if not MIN_MINUTEN <= dauer <= MAX_MINUTEN:
            self._abgelehnt(
                "Bitte eine Dauer zwischen 1 Minute und 12 Stunden einstellen.",
                f"Dauer {dauer} min",
            )
        if steckdose in self.belegte_steckdosen():
            self._abgelehnt(f"{name} läuft bereits.")
        nr = self.freier_wecker()
        if nr is None:
            self._abgelehnt(f"Alle {self.anzahl} Wecker sind belegt. Bitte erst einen beenden.")
        zustand = self.hass.states.get(steckdose)
        if zustand is None or zustand.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._abgelehnt(
                f"{name} ist gerade nicht erreichbar.",
                f"{steckdose} ist {zustand.state if zustand else 'nicht vorhanden'}",
                stufe=logging.ERROR,
            )

        jetzt = dt_util.utcnow().replace(microsecond=0)
        w = Wecker(steckdose, jetzt, jetzt + timedelta(minutes=dauer))
        self.wecker[nr] = w          # zuerst belegen (keine Doppelbelegung)
        await self._speichern()
        self._plane_ende(nr)
        self._verfolge_steckdosen()
        self._anzeige_takt()
        ende_text = dt_util.as_local(w.ende).strftime("%d.%m. %H:%M")
        self.meldung = f"{name} läuft {dauer_text(dauer * 60)}, bis {ende_text} Uhr (Wecker {nr})."
        _LOGGER.info(
            "Wecker %s gestartet: %s (%s), Dauer %s, Ende %s",
            nr, name, steckdose, dauer_text(dauer * 60), ende_text,
        )
        self._benachrichtigen()

        try:
            await self.hass.services.async_call(
                "homeassistant", SERVICE_TURN_ON, {ATTR_ENTITY_ID: steckdose}, blocking=True
            )
        except HomeAssistantError as err:
            _LOGGER.error("Einschalten von %s fehlgeschlagen: %s", steckdose, err)
        # Ist die Steckdose nach HAND_AUS_VERZOEGERUNG_S noch aus, wird der
        # Wecker wieder freigegeben (z. B. Steckdose reagiert nicht).
        self._pruefe_hand_aus(nr, w.steckdose, "ließ sich nicht einschalten")
        return nr

    def _abgelehnt(self, text: str, detail: str = "", stufe: int = logging.WARNING) -> None:
        """Meldung setzen, protokollieren und Fehler für die Oberfläche auslösen."""
        self.meldung = text
        _LOGGER.log(stufe, "Start abgelehnt: %s%s", text, f" ({detail})" if detail else "")
        self._benachrichtigen()
        raise ServiceValidationError(text)

    # ---------------------------------------------------------- Beenden
    async def async_beenden(self, nr: int, grund: str = "gestoppt", ausschalten: bool = True) -> None:
        """Wecker beenden: Zeitgeber lösen, Slot freigeben, Steckdose aus."""
        w = self.wecker.pop(nr, None)
        if (unsub := self._unsub_ende.pop(nr, None)) is not None:
            unsub()
        if (unsub := self._unsub_hand_aus.pop(nr, None)) is not None:
            unsub()
        if w is None:
            _LOGGER.debug("Wecker %s war bereits frei (%s)", nr, grund)
            return
        await self._speichern()
        self._verfolge_steckdosen()
        self._anzeige_takt()
        name = self.name_von(w.steckdose)
        self.meldung = f"{name} ist aus ({grund}, {dt_util.now().strftime('%H:%M')} Uhr)."
        _LOGGER.info(
            "Wecker %s beendet: %s (%s), Grund: %s%s",
            nr, name, w.steckdose, grund, "" if ausschalten else " (Steckdose nicht geschaltet)",
        )
        self._benachrichtigen()
        if ausschalten:
            try:
                await self.hass.services.async_call(
                    "homeassistant", SERVICE_TURN_OFF, {ATTR_ENTITY_ID: w.steckdose}, blocking=True
                )
            except HomeAssistantError as err:
                _LOGGER.error("Ausschalten von %s fehlgeschlagen: %s", w.steckdose, err)

    async def async_beenden_auswahl(self) -> None:
        """Den in "Wecker beenden" gewählten Wecker beenden."""
        option = self.aktuelle_beenden_auswahl()
        if option == OPT_KEIN_WECKER:
            self.meldung = "Es läuft kein Wecker."
            self._benachrichtigen()
            raise ServiceValidationError(self.meldung)
        nr = int(option.split(":", 1)[0].removeprefix("Wecker ").strip())
        await self.async_beenden(nr, "gestoppt")

    # -------------------------------------------------------- Zeitgeber
    @callback
    def _plane_ende(self, nr: int) -> None:
        if (unsub := self._unsub_ende.pop(nr, None)) is not None:
            unsub()
        w = self.wecker[nr]

        async def _abgelaufen(_jetzt: datetime) -> None:
            self._unsub_ende.pop(nr, None)
            _LOGGER.debug("Wecker %s abgelaufen", nr)
            await self.async_beenden(nr, "abgelaufen")

        self._unsub_ende[nr] = async_track_point_in_utc_time(self.hass, _abgelaufen, w.ende)

    @callback
    def _anzeige_takt(self) -> None:
        """Laufzeit/Restzeit regelmäßig neu zeichnen, solange ein Wecker läuft."""
        if self.wecker and self._unsub_anzeige is None:
            # @callback: läuft in der Ereignisschleife (nicht in einem Thread)
            @callback
            def _takt(_jetzt: datetime) -> None:
                self._benachrichtigen()

            self._unsub_anzeige = async_track_time_interval(
                self.hass, _takt, timedelta(seconds=ANZEIGE_INTERVALL_S)
            )
        elif not self.wecker and self._unsub_anzeige is not None:
            self._unsub_anzeige()
            self._unsub_anzeige = None

    @callback
    def _verfolge_steckdosen(self) -> None:
        """Zustandsänderungen der belegten Steckdosen beobachten (Hand-Aus)."""
        if self._unsub_zustand:
            self._unsub_zustand()
            self._unsub_zustand = None
        belegt = sorted(self.belegte_steckdosen())
        if belegt:
            self._unsub_zustand = async_track_state_change_event(
                self.hass, belegt, self._steckdose_geaendert
            )

    @callback
    def _steckdose_geaendert(self, event: Event[EventStateChangedData]) -> None:
        neu = event.data["new_state"]
        eid = event.data["entity_id"]
        for nr, w in self.wecker.items():
            if w.steckdose != eid:
                continue
            if neu is not None and neu.state == STATE_OFF:
                self._pruefe_hand_aus(nr, eid)
            elif (unsub := self._unsub_hand_aus.pop(nr, None)) is not None:
                unsub()   # wieder an (oder unbekannt): Prüfung verwerfen

    @callback
    def _pruefe_hand_aus(
        self, nr: int, steckdose: str, grund: str = "von Hand ausgeschaltet"
    ) -> None:
        """Nach HAND_AUS_VERZOEGERUNG_S prüfen, ob die Steckdose noch aus ist."""
        if (unsub := self._unsub_hand_aus.pop(nr, None)) is not None:
            unsub()

        async def _pruefen(_jetzt: datetime) -> None:
            self._unsub_hand_aus.pop(nr, None)
            w = self.wecker.get(nr)
            zustand = self.hass.states.get(steckdose)
            if w is not None and w.steckdose == steckdose and zustand is not None and zustand.state == STATE_OFF:
                _LOGGER.info("Steckdose %s von Wecker %s ist aus (%s), Wecker wird beendet", steckdose, nr, grund)
                await self.async_beenden(nr, grund, ausschalten=False)

        self._unsub_hand_aus[nr] = async_call_later(self.hass, HAND_AUS_VERZOEGERUNG_S, _pruefen)

    # ---------------------------------------------------------- Speicher
    async def _speichern(self) -> None:
        await self._store.async_save(
            {
                "stunden": self.stunden,
                "minuten": self.minuten,
                "auswahl": self.auswahl,
                "wecker": {str(nr): w.als_dict() for nr, w in self.wecker.items()},
            }
        )
