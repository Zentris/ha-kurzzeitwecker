# Changelog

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
