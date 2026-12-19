"""Konstanten der Integration Kurzzeitwecker.

Ab 3.0.0 hat jede Steckdose ihren eigenen Wecker (eigenes Gerät mit eigenen
Entitäten). Es gibt keine "Anzahl Wecker" und keine Auswahlliste mehr.
"""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "kurzzeitwecker"
VERSION: Final = "3.1.0"

# Plattformen, für die Entitäten angelegt werden
PLATFORMS: Final = ["button", "number", "sensor"]

# Version des Konfigurationseintrags (1 = Kurzzeitwecker 2.x, 2 = ab 3.0.0)
CONFIG_VERSION: Final = 2

# ---------------------------------------------------------------- Konfiguration
CONF_STECKDOSE: Final = "steckdose"           # Entität der Steckdose
CONF_NAME: Final = "name"                     # verständlicher Name
CONF_KENNUNG: Final = "kennung"               # fester Teil der Entitäts-IDs
SUBENTRY_STECKDOSE: Final = "steckdose"       # Typ der Unterpunkte

# Optionen ("Konfigurieren")
CONF_SCHNELLWAHL: Final = "schnellwahl"             # Minuten der Schnellwahl-Knöpfe
CONF_MELDEN_BEI: Final = "melden_bei"               # ["start", "ende"]
CONF_NOTIFY_AKTIONEN: Final = "notify_aktionen"     # z. B. notify.whatsapp_…
CONF_NOTIFY_ENTITAETEN: Final = "notify_entitaeten"  # notify.*-Entitäten
CONF_NTFY_ENTITAETEN: Final = "ntfy_entitaeten"      # ntfy-Themen (notify.* der ntfy-Integration)
CONF_NTFY_TAGS_START: Final = "ntfy_tags_start"      # ntfy-Tags beim Start / Neu stellen
CONF_NTFY_TAGS_ENDE: Final = "ntfy_tags_ende"        # ntfy-Tags beim Ende
CONF_NTFY_PRIORITAET: Final = "ntfy_prioritaet"      # ntfy-Priorität 1 (min) … 5 (max)

MELDEN_START: Final = "start"
MELDEN_ENDE: Final = "ende"

DEFAULT_SCHNELLWAHL: Final = [5, 10, 15, 30, 60]
DEFAULT_MELDEN_BEI: Final = [MELDEN_START, MELDEN_ENDE]
MAX_SCHNELLWAHL: Final = 8           # höchstens so viele Schnellwahl-Knöpfe

# ntfy: Tags sind Emoji-Kurznamen (z. B. "electric_plug" -> 🔌) oder freie Wörter
DEFAULT_NTFY_TAGS_START: Final = ["electric_plug", "hourglass_flowing_sand"]
DEFAULT_NTFY_TAGS_ENDE: Final = ["white_check_mark"]
DEFAULT_NTFY_PRIORITAET: Final = "3"  # 3 = normal

# Erste Steckdose, die bei der Einrichtung vorgeschlagen wird
DEFAULT_STECKDOSE: Final = "switch.ts011f_steckdose_gelb"
DEFAULT_STECKDOSE_NAME: Final = "Diele Steckdose Gelb"

# Welche Entitäten als "Steckdose" ausgewählt werden dürfen
ERLAUBTE_DOMAENEN: Final = ["switch", "light", "fan", "input_boolean"]

# Präfix der Entitäts-IDs je Steckdose, z. B. sensor.kzw_diele_steckdose_gelb_restzeit
ENTITY_PRAEFIX: Final = "kzw"

# ---------------------------------------------------------------- Dauer
MIN_MINUTEN: Final = 1
MAX_MINUTEN: Final = 12 * 60
DEFAULT_EIGENE_DAUER: Final = 30     # Vorgabe der "Eigenen Dauer" je Steckdose

# ---------------------------------------------------------------- Zeiten (s)
START_VERZOEGERUNG_S: Final = 30     # Aufräumen nach HA-Start (Zigbee usw. braucht Zeit)
HAND_AUS_VERZOEGERUNG_S: Final = 10  # so lange muss eine Steckdose aus sein
ANZEIGE_INTERVALL_S: Final = 30      # Aktualisierung von Laufzeit/Restzeit

# Speicher (.storage/kurzzeitwecker.<entry_id>)
STORAGE_VERSION: Final = 1

# ---------------------------------------------------------------- Status
STATUS_BEREIT: Final = "bereit"     # kein Wecker aktiv
STATUS_LAEUFT: Final = "laeuft"
STATUS_NICHT_ERREICHBAR: Final = "nicht_erreichbar"
STATUS_OPTIONEN: Final = [STATUS_BEREIT, STATUS_LAEUFT, STATUS_NICHT_ERREICHBAR]

# ---------------------------------------------------------------- Ereignisse
# Für eigene Automationen (z. B. ntfy, Lampe blinken lassen)
EVENT_GESTARTET: Final = f"{DOMAIN}_gestartet"
EVENT_BEENDET: Final = f"{DOMAIN}_beendet"

# ---------------------------------------------------------------- Dienste
SERVICE_STARTEN: Final = "starten"
SERVICE_BEENDEN: Final = "beenden"
ATTR_STECKDOSE: Final = "steckdose"
ATTR_MINUTEN: Final = "minuten"
