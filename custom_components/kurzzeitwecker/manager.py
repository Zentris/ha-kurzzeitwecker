"""Kernlogik des Kurzzeitweckers.

Ab 3.0.0 hat jede eingerichtete Steckdose ihren eigenen Wecker. Der Manager
hält den gesamten Zustand (laufende Wecker, "Eigene Dauer" je Steckdose,
letzte Meldung) und speichert ihn in .storage, damit laufende Wecker einen
Neustart von Home Assistant überstehen. Die Entitäten lesen nur aus dem
Manager und melden sich als "Zuhörer" an, um bei Änderungen neu gezeichnet
zu werden.

Begriffe:
  Steckdose  eine schaltbare Entität (meist switch.*) mit verständlichem
             Namen; in HA ein Unterpunkt ("Subentry") der Integration und
             ein eigenes Gerät
  Wecker     hält "seine" Steckdose für eine bestimmte Zeit eingeschaltet;
             Schlüssel ist die subentry_id der Steckdose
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
    CoreState,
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
    DEFAULT_EIGENE_DAUER,
    DEFAULT_MELDEN_BEI,
    DEFAULT_NTFY_PRIORITAET,
    DEFAULT_NTFY_TAGS_ENDE,
    DEFAULT_NTFY_TAGS_START,
    DEFAULT_SCHNELLWAHL,
    DOMAIN,
    EVENT_BEENDET,
    EVENT_GESTARTET,
    HAND_AUS_VERZOEGERUNG_S,
    MAX_MINUTEN,
    MELDEN_ENDE,
    MELDEN_START,
    MIN_MINUTEN,
    START_VERZOEGERUNG_S,
    STATUS_BEREIT,
    STATUS_LAEUFT,
    STATUS_NICHT_ERREICHBAR,
    STORAGE_VERSION,
    SUBENTRY_STECKDOSE,
)

_LOGGER = logging.getLogger(__package__)

# Kopfzeile der Benachrichtigungen an notify-Entitäten
NOTIFY_TITEL = "Kurzzeitwecker"


@dataclass
class Steckdose:
    """Eine eingerichtete Steckdose (aus einem Unterpunkt der Integration)."""

    sid: str            # subentry_id = Schlüssel des Weckers
    entity_id: str      # z. B. switch.ts011f_steckdose_gelb
    name: str           # verständlicher Name, z. B. "Diele Steckdose Gelb"
    kennung: str        # fester Teil der Entitäts-IDs, z. B. "diele_steckdose_gelb"


@dataclass
class Wecker:
    """Ein laufender Wecker."""

    steckdose: str      # Entitäts-ID der Steckdose
    name: str           # Name beim Start (für Meldungen, falls die Steckdose entfernt wird)
    start: datetime     # UTC
    ende: datetime      # UTC

    def als_dict(self) -> dict[str, str]:
        """Für den Speicher."""
        return {
            "steckdose": self.steckdose,
            "name": self.name,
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
            steckdose = str(daten["steckdose"])
            return cls(steckdose, str(daten.get("name") or steckdose), start, ende)
        except (KeyError, TypeError, ValueError):
            return None


def dauer_lesbar(minuten: float) -> str:
    """Minuten für Menschen, z. B. 45 -> "45 min", 90 -> "1 h 30 min"."""
    m = max(int(round(minuten)), 0)
    stunden, rest = divmod(m, 60)
    if stunden and rest:
        return f"{stunden} h {rest} min"
    if stunden:
        return f"{stunden} h"
    return f"{rest} min"


class KurzzeitweckerManager:
    """Verwaltet die Wecker aller Steckdosen einer Konfiguration."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        opt = entry.options
        # Optionen ("Konfigurieren")
        self.schnellwahl: list[int] = sorted(
            {int(x) for x in opt.get(CONF_SCHNELLWAHL, DEFAULT_SCHNELLWAHL)}
        )
        self.melden_bei: list[str] = list(opt.get(CONF_MELDEN_BEI, DEFAULT_MELDEN_BEI))
        self.notify_aktionen: list[str] = list(opt.get(CONF_NOTIFY_AKTIONEN, []))
        self.notify_entitaeten: list[str] = list(opt.get(CONF_NOTIFY_ENTITAETEN, []))
        # ntfy: eigene Empfänger, weil nur ntfy.publish Tags und Priorität kennt
        self.ntfy_entitaeten: list[str] = list(opt.get(CONF_NTFY_ENTITAETEN, []))
        self.ntfy_tags: dict[str, list[str]] = {
            MELDEN_START: list(opt.get(CONF_NTFY_TAGS_START, DEFAULT_NTFY_TAGS_START)),
            MELDEN_ENDE: list(opt.get(CONF_NTFY_TAGS_ENDE, DEFAULT_NTFY_TAGS_ENDE)),
        }
        self.ntfy_prioritaet: int = int(opt.get(CONF_NTFY_PRIORITAET, DEFAULT_NTFY_PRIORITAET))
        # Steckdosen aus den Unterpunkten
        self.steckdosen: dict[str, Steckdose] = {
            sub.subentry_id: Steckdose(
                sub.subentry_id,
                sub.data[CONF_STECKDOSE],
                sub.data[CONF_NAME],
                sub.data.get(CONF_KENNUNG) or sub.subentry_id.lower(),
            )
            for sub in entry.get_subentries_of_type(SUBENTRY_STECKDOSE)
        }
        self.wecker: dict[str, Wecker] = {}
        self.eigene_dauer: dict[str, int] = {}
        self.meldung: str = "Bereit."
        # Geräte-ID von "Kurzzeitwecker"; wird in async_setup_entry gesetzt
        self.haupt_geraet_id: str | None = None
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._zuhoerer: set[Callable[[], None]] = set()
        self._unsub_ende: dict[str, CALLBACK_TYPE] = {}
        self._unsub_hand_aus: dict[str, CALLBACK_TYPE] = {}
        self._unsub_zustand: CALLBACK_TYPE | None = None
        self._unsub_anzeige: CALLBACK_TYPE | None = None
        self._unsub_start: list[CALLBACK_TYPE] = []

    # ================================================================ Laden
    async def async_laden(self) -> None:
        """Gespeicherten Zustand laden und laufende Wecker fortsetzen."""
        daten = await self._store.async_load() or {}
        nach_entitaet = {s.entity_id: sid for sid, s in self.steckdosen.items()}

        for schluessel, wdaten in (daten.get("wecker") or {}).items():
            w = Wecker.aus_dict(wdaten)
            if w is None:
                _LOGGER.warning("Ungültiger Eintrag im Speicher verworfen: %s", wdaten)
                continue
            sid = str(schluessel)
            if sid.isdigit():
                # Speicherformat 2.x: Schlüssel war die Wecker-Nummer
                sid = nach_entitaet.get(w.steckdose, f"verwaist_{w.steckdose}")
                _LOGGER.info("Wecker aus Version 2.x übernommen: %s -> %s", w.steckdose, sid)
            if (s := self.steckdosen.get(sid)) is not None:
                w.name = s.name          # Umbenennung übernehmen
            self.wecker[sid] = w

        for sid, minuten in (daten.get("eigene_dauer") or {}).items():
            if sid in self.steckdosen and MIN_MINUTEN <= int(minuten) <= MAX_MINUTEN:
                self.eigene_dauer[sid] = int(minuten)

        jetzt = dt_util.utcnow()
        for sid, w in self.wecker.items():
            if sid in self.steckdosen and w.ende > jetzt:
                self._plane_ende(sid)
                _LOGGER.info(
                    "Wecker %s (%s) läuft nach dem Laden weiter bis %s",
                    w.name, w.steckdose,
                    dt_util.as_local(w.ende).strftime("%d.%m.%Y %H:%M:%S"),
                )
        self._verfolge_steckdosen()
        self._anzeige_takt()

        if self.hass.state is CoreState.running:
            # Neuladen im laufenden Betrieb (z. B. Steckdose gelöscht):
            # verwaiste Wecker sofort beenden, alles andere läuft weiter.
            self.hass.async_create_task(self._verwaiste_beenden())
        else:
            # Nach dem Start von HA (und START_VERZOEGERUNG_S) aufräumen.
            @callback
            def _gestartet(_hass: HomeAssistant) -> None:
                self._unsub_start.append(
                    async_call_later(self.hass, START_VERZOEGERUNG_S, self._aufraeumen)
                )

            self._unsub_start.append(async_at_started(self.hass, _gestartet))

    async def _verwaiste_beenden(self) -> None:
        """Wecker, deren Steckdose nicht mehr eingerichtet ist, beenden."""
        for sid in [s for s in self.wecker if s not in self.steckdosen]:
            _LOGGER.warning(
                "Steckdose %s ist nicht mehr eingerichtet, Wecker wird beendet",
                self.wecker[sid].steckdose,
            )
            await self.async_beenden(sid, "Steckdose entfernt")

    async def _aufraeumen(self, _jetzt: datetime) -> None:
        """Prüfung nach dem Start von HA."""
        await self._verwaiste_beenden()
        jetzt = dt_util.utcnow()
        for sid, w in list(self.wecker.items()):
            zustand = self.hass.states.get(w.steckdose)
            if w.ende <= jetzt:
                _LOGGER.warning(
                    "Wecker %s (%s) ist während des Neustarts abgelaufen und wird beendet",
                    w.name, w.steckdose,
                )
                await self.async_beenden(sid, "während Neustart abgelaufen")
            elif zustand is not None and zustand.state == STATE_OFF:
                _LOGGER.warning(
                    "Wecker %s (%s): Steckdose ist nach dem Start aus, Wecker wird beendet",
                    w.name, w.steckdose,
                )
                await self.async_beenden(sid, "nach Neustart aus", ausschalten=False)
            else:
                _LOGGER.debug("Wecker %s nach Start in Ordnung (%s)", w.name, w.steckdose)

    @callback
    def async_entladen(self) -> None:
        """Alle Zeitgeber und Abos lösen (beim Entladen/Neuladen).

        Laufende Wecker bleiben im Speicher und laufen nach dem Laden weiter.
        """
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

    # ============================================================== Zuhörer
    @callback
    def anmelden(self, rueckruf: Callable[[], None]) -> Callable[[], None]:
        """Entität für Änderungen anmelden; liefert die Abmeldung zurück."""
        self._zuhoerer.add(rueckruf)
        return lambda: self._zuhoerer.discard(rueckruf)

    @callback
    def _benachrichtigen(self) -> None:
        for rueckruf in list(self._zuhoerer):
            rueckruf()

    # ============================================================= Abfragen
    def status(self, sid: str) -> str:
        """Zustand des Weckers einer Steckdose (siehe STATUS_*)."""
        if sid in self.wecker:
            return STATUS_LAEUFT
        s = self.steckdosen.get(sid)
        zustand = self.hass.states.get(s.entity_id) if s else None
        if zustand is None or zustand.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return STATUS_NICHT_ERREICHBAR
        return STATUS_BEREIT

    def dauer_von(self, sid: str) -> int:
        """Eingestellte "Eigene Dauer" einer Steckdose in Minuten."""
        return self.eigene_dauer.get(sid, DEFAULT_EIGENE_DAUER)

    def sid_von_entitaet(self, entity_id: str) -> str | None:
        """subentry_id zur Entität einer Steckdose (für die Dienste)."""
        return next((sid for sid, s in self.steckdosen.items() if s.entity_id == entity_id), None)

    # ============================================================= Eingaben
    async def async_setze_dauer(self, sid: str, minuten: int) -> None:
        """"Eigene Dauer" einer Steckdose setzen (bleibt gespeichert)."""
        self.eigene_dauer[sid] = minuten
        await self._speichern()
        self._benachrichtigen()

    # ============================================================== Starten
    async def async_starten(self, sid: str, minuten: int | None = None) -> None:
        """Wecker einer Steckdose starten bzw. neu stellen.

        minuten=None: die "Eigene Dauer" der Steckdose. Läuft der Wecker
        schon, wird er auf die neue Dauer (ab jetzt) umgestellt; der
        Startzeitpunkt bleibt. Ungültige Eingaben führen zu einer Meldung
        und einem ServiceValidationError (erscheint in der Oberfläche als
        Hinweis).
        """
        s = self.steckdosen.get(sid)
        if s is None:
            self._abgelehnt("Diese Steckdose ist nicht eingerichtet.", sid)
        dauer = self.dauer_von(sid) if minuten is None else int(minuten)
        if not MIN_MINUTEN <= dauer <= MAX_MINUTEN:
            self._abgelehnt(
                "Bitte eine Dauer zwischen 1 Minute und 12 Stunden einstellen.",
                f"{s.name}: Dauer {dauer} min",
            )
        zustand = self.hass.states.get(s.entity_id)
        if zustand is None or zustand.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._abgelehnt(
                f"{s.name} ist gerade nicht erreichbar.",
                f"{s.entity_id} ist {zustand.state if zustand else 'nicht vorhanden'}",
                stufe=logging.ERROR,
            )

        jetzt = dt_util.utcnow().replace(microsecond=0)
        alt = self.wecker.get(sid)
        neu_gestellt = alt is not None
        w = Wecker(s.entity_id, s.name, alt.start if alt else jetzt, jetzt + timedelta(minutes=dauer))
        self.wecker[sid] = w          # zuerst belegen, dann schalten
        await self._speichern()
        self._plane_ende(sid)
        self._anzeige_takt()
        bis = dt_util.as_local(w.ende).strftime("%H:%M")
        if neu_gestellt:
            self.meldung = f"{s.name} neu gestellt: noch {dauer_lesbar(dauer)}, bis {bis} Uhr."
            text = f"{s.name} neu gestellt auf {dauer_lesbar(dauer)} (bis {bis} Uhr)"
        else:
            self.meldung = f"{s.name} läuft {dauer_lesbar(dauer)}, bis {bis} Uhr."
            text = f"{s.name} eingeschaltet für {dauer_lesbar(dauer)} (bis {bis} Uhr)"
        _LOGGER.info(
            "Wecker %s %s (%s), Dauer %s, Ende %s",
            s.name, "neu gestellt" if neu_gestellt else "gestartet",
            s.entity_id, dauer_lesbar(dauer), dt_util.as_local(w.ende).strftime("%d.%m. %H:%M"),
        )
        self._benachrichtigen()
        self.hass.bus.async_fire(
            EVENT_GESTARTET,
            {
                "steckdose": s.entity_id,
                "name": s.name,
                "minuten": dauer,
                "start": dt_util.as_local(w.start).isoformat(),
                "ende": dt_util.as_local(w.ende).isoformat(),
                "neu_gestellt": neu_gestellt,
            },
        )
        if MELDEN_START in self.melden_bei:
            self._melden(text, MELDEN_START)

        if not neu_gestellt or (zustand is not None and zustand.state == STATE_OFF):
            try:
                await self.hass.services.async_call(
                    "homeassistant", SERVICE_TURN_ON, {ATTR_ENTITY_ID: s.entity_id}, blocking=True
                )
            except HomeAssistantError as err:
                _LOGGER.error("Einschalten von %s fehlgeschlagen: %s", s.entity_id, err)
            # Ist die Steckdose nach HAND_AUS_VERZOEGERUNG_S noch aus, wird der
            # Wecker beendet (z. B. Steckdose reagiert nicht).
            self._pruefe_hand_aus(sid, "ließ sich nicht einschalten")

    async def async_starten_entitaet(self, entity_id: str, minuten: int) -> None:
        """Für den Dienst kurzzeitwecker.starten (Steckdose per Entitäts-ID)."""
        sid = self.sid_von_entitaet(entity_id)
        if sid is None:
            self._abgelehnt(f"{entity_id} ist keine eingerichtete Steckdose.")
        await self.async_starten(sid, minuten)

    def _abgelehnt(self, text: str, detail: str = "", stufe: int = logging.WARNING) -> None:
        """Meldung setzen, protokollieren und Fehler für die Oberfläche auslösen."""
        self.meldung = text
        _LOGGER.log(stufe, "Abgelehnt: %s%s", text, f" ({detail})" if detail else "")
        self._benachrichtigen()
        raise ServiceValidationError(text)

    # ============================================================== Beenden
    async def async_beenden(self, sid: str, grund: str = "gestoppt", ausschalten: bool = True) -> None:
        """Wecker beenden: Zeitgeber lösen, Steckdose ausschalten, melden."""
        w = self.wecker.pop(sid, None)
        if (unsub := self._unsub_ende.pop(sid, None)) is not None:
            unsub()
        if (unsub := self._unsub_hand_aus.pop(sid, None)) is not None:
            unsub()
        if w is None:
            _LOGGER.debug("Wecker %s lief nicht (%s)", sid, grund)
            return
        await self._speichern()
        self._anzeige_takt()
        laufzeit_min = (dt_util.utcnow() - w.start).total_seconds() / 60
        self.meldung = f"{w.name} ist aus ({grund}, {dt_util.now().strftime('%H:%M')} Uhr)."
        _LOGGER.info(
            "Wecker %s beendet (%s), Grund: %s, Laufzeit %s%s",
            w.name, w.steckdose, grund, dauer_lesbar(laufzeit_min),
            "" if ausschalten else " (Steckdose nicht geschaltet)",
        )
        self._benachrichtigen()
        self.hass.bus.async_fire(
            EVENT_BEENDET,
            {
                "steckdose": w.steckdose,
                "name": w.name,
                "grund": grund,
                "start": dt_util.as_local(w.start).isoformat(),
                "laufzeit_minuten": round(laufzeit_min),
            },
        )
        if MELDEN_ENDE in self.melden_bei:
            self._melden(
                f"{w.name} ausgeschaltet nach {dauer_lesbar(laufzeit_min)} ({grund})", MELDEN_ENDE
            )
        if ausschalten:
            try:
                await self.hass.services.async_call(
                    "homeassistant", SERVICE_TURN_OFF, {ATTR_ENTITY_ID: w.steckdose}, blocking=True
                )
            except HomeAssistantError as err:
                _LOGGER.error("Ausschalten von %s fehlgeschlagen: %s", w.steckdose, err)

    async def async_beenden_entitaet(self, entity_id: str) -> None:
        """Für den Dienst kurzzeitwecker.beenden (Steckdose per Entitäts-ID)."""
        sid = self.sid_von_entitaet(entity_id)
        if sid is None:
            self._abgelehnt(f"{entity_id} ist keine eingerichtete Steckdose.")
        await self.async_stoppen(sid, "gestoppt (Dienst)")

    async def async_stoppen(self, sid: str, grund: str = "gestoppt") -> None:
        """Stopp-Knopf: beendet den Wecker; läuft keiner, gibt es einen Hinweis."""
        if sid not in self.wecker:
            name = self.steckdosen[sid].name if sid in self.steckdosen else sid
            self._abgelehnt(f"Für {name} läuft kein Wecker.", stufe=logging.INFO)
        await self.async_beenden(sid, grund)

    # ======================================================== Benachrichtigung
    @callback
    def _melden(self, text: str, art: str) -> None:
        """Benachrichtigung im Hintergrund senden (Fehler blockieren nichts).

        art: MELDEN_START oder MELDEN_ENDE (wählt die ntfy-Tags).
        """
        if not (self.notify_aktionen or self.notify_entitaeten or self.ntfy_entitaeten):
            return
        zeile = f"* {dt_util.now().strftime('%d.%m.%y %H:%M')} Kurzzeitwecker: {text}"
        self.hass.async_create_task(self._senden(zeile, art), f"{DOMAIN}_melden")

    async def _senden(self, zeile: str, art: str) -> None:
        # 1) Benachrichtigungs-Aktionen, z. B. notify.whatsapp_message_zu_ralf_senden
        for aktion in self.notify_aktionen:
            domain, _, dienst = aktion.partition(".")
            if not self.hass.services.has_service(domain, dienst):
                _LOGGER.warning("Benachrichtigung: Aktion %s gibt es nicht (mehr)", aktion)
                continue
            try:
                await self.hass.services.async_call(domain, dienst, {"message": zeile}, blocking=True)
                _LOGGER.debug("Benachrichtigung über %s gesendet: %s", aktion, zeile)
            except Exception as err:  # noqa: BLE001 – eine Störung darf den Wecker nicht stoppen
                _LOGGER.error("Benachrichtigung über %s fehlgeschlagen: %s", aktion, err)
        # 2) notify-Entitäten (neue Art, notify.send_message)
        if self.notify_entitaeten:
            try:
                await self.hass.services.async_call(
                    "notify",
                    "send_message",
                    {ATTR_ENTITY_ID: self.notify_entitaeten, "message": zeile, "title": NOTIFY_TITEL},
                    blocking=True,
                )
                _LOGGER.debug("Benachrichtigung an %s gesendet: %s", self.notify_entitaeten, zeile)
            except Exception as err:  # noqa: BLE001
                _LOGGER.error(
                    "Benachrichtigung an %s fehlgeschlagen: %s", self.notify_entitaeten, err
                )
        # 3) ntfy-Themen mit Tags und Priorität (ntfy.publish)
        if self.ntfy_entitaeten:
            daten: dict[str, Any] = {
                ATTR_ENTITY_ID: self.ntfy_entitaeten,
                "title": NOTIFY_TITEL,
                "message": zeile,
                "priority": self.ntfy_prioritaet,
            }
            if tags := self.ntfy_tags.get(art):
                daten["tags"] = tags
            if not self.hass.services.has_service("ntfy", "publish"):
                _LOGGER.warning("Benachrichtigung: die ntfy-Integration ist nicht geladen")
                return
            try:
                await self.hass.services.async_call("ntfy", "publish", daten, blocking=True)
                _LOGGER.debug("ntfy an %s gesendet (Tags %s): %s", self.ntfy_entitaeten, daten.get("tags"), zeile)
            except Exception as err:  # noqa: BLE001
                _LOGGER.error("ntfy an %s fehlgeschlagen: %s", self.ntfy_entitaeten, err)

    # ============================================================ Zeitgeber
    @callback
    def _plane_ende(self, sid: str) -> None:
        if (unsub := self._unsub_ende.pop(sid, None)) is not None:
            unsub()
        w = self.wecker[sid]

        async def _abgelaufen(_jetzt: datetime) -> None:
            self._unsub_ende.pop(sid, None)
            _LOGGER.debug("Wecker %s abgelaufen", w.name)
            await self.async_beenden(sid, "abgelaufen")

        self._unsub_ende[sid] = async_track_point_in_utc_time(self.hass, _abgelaufen, w.ende)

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
        """Alle Steckdosen beobachten: Status (erreichbar?) und Hand-Aus."""
        if self._unsub_zustand:
            self._unsub_zustand()
            self._unsub_zustand = None
        entitaeten = sorted({s.entity_id for s in self.steckdosen.values()})
        if entitaeten:
            self._unsub_zustand = async_track_state_change_event(
                self.hass, entitaeten, self._steckdose_geaendert
            )

    @callback
    def _steckdose_geaendert(self, event: Event[EventStateChangedData]) -> None:
        neu = event.data["new_state"]
        eid = event.data["entity_id"]
        for sid, w in self.wecker.items():
            if w.steckdose != eid:
                continue
            if neu is not None and neu.state == STATE_OFF:
                self._pruefe_hand_aus(sid)
            elif (unsub := self._unsub_hand_aus.pop(sid, None)) is not None:
                unsub()   # wieder an (oder unbekannt): Prüfung verwerfen
        self._benachrichtigen()   # Status "nicht erreichbar" aktualisieren

    @callback
    def _pruefe_hand_aus(self, sid: str, grund: str = "von Hand ausgeschaltet") -> None:
        """Nach HAND_AUS_VERZOEGERUNG_S prüfen, ob die Steckdose noch aus ist."""
        if (unsub := self._unsub_hand_aus.pop(sid, None)) is not None:
            unsub()
        steckdose = self.wecker[sid].steckdose

        async def _pruefen(_jetzt: datetime) -> None:
            self._unsub_hand_aus.pop(sid, None)
            w = self.wecker.get(sid)
            zustand = self.hass.states.get(steckdose)
            if w is not None and zustand is not None and zustand.state == STATE_OFF:
                _LOGGER.info("Steckdose %s ist aus (%s), Wecker wird beendet", steckdose, grund)
                await self.async_beenden(sid, grund, ausschalten=False)

        self._unsub_hand_aus[sid] = async_call_later(self.hass, HAND_AUS_VERZOEGERUNG_S, _pruefen)

    # ============================================================= Speicher
    async def _speichern(self) -> None:
        await self._store.async_save(
            {
                "wecker": {sid: w.als_dict() for sid, w in self.wecker.items()},
                "eigene_dauer": dict(self.eigene_dauer),
            }
        )
