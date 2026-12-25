# Changelog

## 3.2.1 – 25.12.2026
### Behoben
- Warnung im HA-Protokoll „calls `device_registry.async_get_or_create` with a
  deprecated `via_device` parameter“ (wäre ab HA 2027.8 ein Fehler). Die Geräte
  der Steckdosen verweisen jetzt über die Geräte-ID auf „Kurzzeitwecker“.
  Keine Änderung an Bedienung oder Entitäten.

## 3.2.0 – 20.12.2026
### Hinzugefügt
- Ordner `docs/` mit Bildern einer Beispiel-Installation (`docs/example.md`).

## 3.1.0 – 19.12.2026
### Hinzugefügt
- ntfy-Benachrichtigung mit **Tags** und Priorität: unter „Konfigurieren“
  ntfy-Themen wählen (z. B. `notify.alles`), Tags getrennt für Start und Ende
  (Vorgabe 🔌 ⏳ bzw. ✅, eigene Tags möglich) und Priorität 1 bis 5.

## 3.0.0 – 19.12.2026
Große Änderung: Bitte vor dem Update Abschnitt 1 der README lesen (alte Karte ersetzen).
### Geändert
- **Jede Steckdose hat ihren eigenen Wecker** und ist ein eigenes Gerät mit
  verständlichem Namen. Alle Steckdosen können gleichzeitig laufen.
- Eigene Entitäten je Steckdose (`…kzw_<kennung>_…`): Status, Start, Ende,
  Laufzeit, Restzeit, eigene Dauer, Start, Stopp und Schnellwahl. Sie lassen
  sich einzeln überall im Dashboard anordnen.
- Laufzeit und Restzeit sind jetzt Dauer-Sensoren in Minuten (Anzeige z. B.
  „1 h 5 min“) und fluten den Verlauf nicht mehr.
- Dienst `kurzzeitwecker.beenden` erwartet jetzt `steckdose` statt `wecker`.
- Attribut `laufend` von `sensor.kurzzeitwecker_uebersicht` ist eine Liste.
### Hinzugefügt
- Schnellwahl-Knöpfe 5, 10, 15, 30, 60 min (unter „Konfigurieren“ änderbar,
  höchstens 8). Während des Laufs stellt ein Tipp den Wecker neu.
- Eigene Dauer je Steckdose (1 bis 720 min), bleibt gespeichert.
- Benachrichtigung bei Start und Ende über Benachrichtigungs-Aktionen
  (z. B. WhatsApp) und/oder notify-Entitäten.
- Ereignisse `kurzzeitwecker_gestartet` und `kurzzeitwecker_beendet` für
  eigene Automationen.
- Status „Nicht erreichbar“, wenn die Steckdose nicht verfügbar ist.
- Beispielkarten: eine Steckdose, Übersicht, Verlauf.
- Automatischer Umstieg von 2.x: Steckdosen, Namen und laufende Wecker
  werden übernommen, alte Entitäten entfernt.
### Entfernt
- Auswahlliste der Steckdosen, „Anzahl Wecker“, Regler Stunden/Minuten,
  „Laufender Wecker“ und die Wecker-Nummern.
### Behoben
- Wird eine Steckdose mit laufendem Wecker gelöscht, wird sie jetzt
  ausgeschaltet (vorher lief der Wecker ohne Anzeige weiter).

## 2.0.2 – 18.12.2026
### Hinzugefügt
- Lizenz (MIT), vom Marketplace für die Aufnahme verlangt
- Kategorien im `manifest.json` (`helpers`, `plugs_switches`), damit die Integration
  im Marketplace und unter „Integration hinzufügen“ richtig einsortiert wird
### Geändert
- Keine Änderung an der Funktion. Ein Update von 2.0.1 ist ohne Anpassungen möglich.

## 2.0.1 – 18.12.2026
### Geändert
- Auf den Marketplace ausgerichtet (Nachfolger von HACS seit HA 2026.11): Metadaten im
  `manifest.json` (`documentation`, `issue_tracker`, `codeowners`), Installationsanleitung
  „Einstellungen › Marketplace › Add from link“
- Übersetzungen nur noch in `translations/` (ohne `strings.json`), wie vom Marketplace verlangt
### Hinzugefügt
- Symbol der Integration (`brand/icon.png`)
- Automatische Prüfung des Repositorys (hassfest und Marketplace-Validierung)

## 2.0.0 – 18.12.2026
### Hinzugefügt
- Eigene Home-Assistant-Integration (`custom_components/kurzzeitwecker`), installierbar über HACS oder von Hand
- Einrichtung in der Oberfläche: Anzahl der Wecker und erste Steckdose
  (vorbelegt: `switch.ts011f_steckdose_gelb` → „Diele Steckdose Gelb“)
- Steckdosen als Unterpunkte der Integration: hinzufügen, umbenennen, löschen ohne YAML
- Anzahl der Wecker über „Konfigurieren“ (1 bis 10, Start mit 2)
- Dynamische Dashboard-Karte, passt sich jeder Anzahl Wecker an (Tabelle „Laufende Wecker“)
- Wecker vorzeitig beenden über Auswahl + Knopf sowie je Wecker ein eigener Stopp-Knopf
- Dienste `kurzzeitwecker.starten` (mit Rückgabe der Wecker-Nummer) und `kurzzeitwecker.beenden`
- Hinweise direkt in der Oberfläche bei ungültigen Eingaben
- Erkennung, wenn sich eine Steckdose beim Start nicht einschalten lässt
- `update.sh` für die Installation per Terminal

### Geändert
- Laufende Wecker werden in `.storage` gespeichert statt in Timer-Helfern
- Logging über `custom_components.kurzzeitwecker` (Stufen debug/info/warning/error)

### Entfernt
- Package `kurzzeitwecker.yaml` und alle zugehörigen Helfer (input_select, input_number,
  input_text, input_datetime, timer, Template-Sensoren, Skripte, Automation).
  Vorher die alte Version entfernen (README, Abschnitt 1).

## 1.1.0 – 18.12.2026
- Auf HA Core 2026.12.2 umgestellt und getestet
- Ersatzname über `entity_name()` statt `friendly_name`

## 1.0.0 – 18.12.2026
- Erste Version als Package mit 3 Weckern
