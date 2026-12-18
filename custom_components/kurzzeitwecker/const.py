"""Konstanten der Integration Kurzzeitwecker."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "kurzzeitwecker"
VERSION: Final = "2.0.1"

# Plattformen, für die Entitäten angelegt werden
PLATFORMS: Final = ["button", "number", "select", "sensor"]

# Konfiguration
CONF_ANZAHL: Final = "anzahl_wecker"          # Anzahl nutzbarer Wecker
CONF_STECKDOSE: Final = "steckdose"           # Entität der Steckdose
CONF_NAME: Final = "name"                     # verständlicher Name
SUBENTRY_STECKDOSE: Final = "steckdose"       # Typ der Unterpunkte

DEFAULT_ANZAHL: Final = 2
MIN_ANZAHL: Final = 1
MAX_ANZAHL: Final = 10

# Erste Steckdose, die bei der Einrichtung vorgeschlagen wird
DEFAULT_STECKDOSE: Final = "switch.ts011f_steckdose_gelb"
DEFAULT_STECKDOSE_NAME: Final = "Diele Steckdose Gelb"

# Welche Entitäten als "Steckdose" ausgewählt werden dürfen
ERLAUBTE_DOMAENEN: Final = ["switch", "light", "fan", "input_boolean"]

# Dauer
MIN_MINUTEN: Final = 1
MAX_MINUTEN: Final = 12 * 60

# Zeiten in Sekunden
START_VERZOEGERUNG_S: Final = 30   # Aufräumen nach HA-Start (Zigbee usw. braucht Zeit)
HAND_AUS_VERZOEGERUNG_S: Final = 10  # so lange muss eine Steckdose aus sein
ANZEIGE_INTERVALL_S: Final = 30    # Aktualisierung von Laufzeit/Restzeit (h:mm)

# Speicher (.storage/kurzzeitwecker.<entry_id>)
STORAGE_VERSION: Final = 1

# Hinweistexte in den Auswahllisten (beginnen immer mit "–")
OPT_KEINE_STECKDOSE: Final = "– keine Steckdose eingerichtet –"
OPT_ALLE_BELEGT: Final = "– alle Wecker belegt –"
OPT_KEINE_FREI: Final = "– keine freie Steckdose –"
OPT_KEIN_WECKER: Final = "– kein Wecker läuft –"

# Dienste
SERVICE_STARTEN: Final = "starten"
SERVICE_BEENDEN: Final = "beenden"
ATTR_STECKDOSE: Final = "steckdose"
ATTR_MINUTEN: Final = "minuten"
ATTR_WECKER: Final = "wecker"
