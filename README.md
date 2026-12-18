# Kurzzeitwecker für Steckdosen (Home-Assistant-Integration)

Version: 2.0.2 · Voraussetzung: Home Assistant 2026.12 oder neuer
(getestet mit Core 2026.12.2 und Frontend 20261125.5)

Schaltet eine Steckdose für eine einstellbare Zeit (1 Minute bis 12 Stunden)
ein und danach automatisch wieder aus. Mehrere Wecker laufen gleichzeitig
(Start: 2, einstellbar 1 bis 10). Die Bedienung ist für Mitbewohner ohne
HA-Kenntnisse gedacht: Sie sehen nur verständliche Namen, und die Auswahl
zeigt nur Steckdosen, die gerade nicht laufen.

**Neu in 2.0.0:** Der Kurzzeitwecker ist jetzt eine eigene Integration. Du
richtest Steckdosen und die Anzahl der Wecker komplett in der Oberfläche ein
(Einstellungen › Geräte & Dienste). Es muss keine YAML-Datei mehr bearbeitet
werden.

---

## 1. Alte Version 1.x entfernen (nur falls vorhanden)
1. Datei `/config/packages/kurzzeitwecker.yaml` löschen, falls es sie gibt.
2. Die alte Dashboard-Karte (mit „Wecker 1“, „Wecker 2“, „Wecker 3“) löschen.
3. HA neu starten.

> Warum 1.x bei dir nicht lief: Die Karte zeigt „Entität nicht gefunden“, wenn
> das Package nicht geladen wird (Packages nicht in `configuration.yaml`
> eingeschaltet oder Datei im falschen Ordner). Die „4 Wecker“ waren
> vermutlich die vier Kästen der alten Karte im Bearbeiten-Modus: die
> Bedienung plus „Wecker 1“ bis „Wecker 3“. Das alles fällt mit 2.0.0 weg.

## 2. Installation

### Weg A: über den Marketplace (empfohlen)
Seit Home Assistant 2026.11 ist HACS als **Marketplace** fest eingebaut
(Einstellungen › Marketplace). Ein eigenes HACS gibt es nicht mehr.
1. **Einstellungen › Marketplace**, oben rechts **„Add from link“**
   (in der deutschen Oberfläche sinngemäß „Über Link hinzufügen“).
2. Repository eintragen: `https://github.com/Zentris/ha-kurzzeitwecker`
   bzw. `Zentris/ha-kurzzeitwecker`, Typ **Integration**.
   Beim ersten Mal fragt der Marketplace nach einer GitHub-Anmeldung.
3. Die Seite **Kurzzeitwecker** öffnen › **Installieren** › Version bestätigen.
4. Danach öffnet sich meist direkt die Einrichtung (Abschnitt 3). Falls eine
   Reparaturmeldung einen Neustart verlangt: **Einstellungen › System › Neu starten**.

Wichtig: Der Marketplace liest nur **öffentliche** GitHub-Repositories.
Updates erscheinen unter **Einstellungen › Updates** (Prüfung alle 48 Stunden);
nach einem Update HA neu starten.

### Weg B: von Hand (ohne Marketplace)
Du brauchst Zugriff auf den Ordner `/config`, z. B. mit der App (Add-on)
**File editor** oder **Samba share**.
1. Im Ordner `/config` den Ordner `custom_components` anlegen (falls es ihn
   noch nicht gibt), darin den Ordner `kurzzeitwecker`.
2. Den **Inhalt** von `kurzzeitwecker-2.0.2.zip` in
   `/config/custom_components/kurzzeitwecker/` kopieren. Danach muss es
   die Datei `/config/custom_components/kurzzeitwecker/manifest.json` geben.
3. **Einstellungen › System › Neu starten**

Mit dem Add-on „Terminal & SSH“ geht das auch per Befehl (ZIP vorher nach
`/config/www` oder `/share` hochladen):
```bash
mkdir -p ~/pakete && unzip kurzzeitwecker-2.0.2.zip -d ~/pakete/kurzzeitwecker-2.0.2
~/pakete/kurzzeitwecker-2.0.2/update.sh -d /config/custom_components/kurzzeitwecker --dry-run
~/pakete/kurzzeitwecker-2.0.2/update.sh -d /config/custom_components/kurzzeitwecker
ha core restart
```
Spätere Updates: `cd /config/custom_components/kurzzeitwecker && ./update.sh -z <neues-zip>`,
danach `ha core restart`. Rückgängig: `./update.sh --rollback`. Alle Optionen:
`./update.sh --help`.

## 3. Einrichten
1. **Einstellungen › Geräte & Dienste › + Integration hinzufügen**
2. **Kurzzeitwecker** suchen und auswählen.
   (Wird er nicht gefunden: Schritt 2 prüfen und HA neu starten. Eventuell
   hilft im Browser einmal Strg+F5.)
3. Im Formular steht schon:
   - Anzahl Wecker: **2**
   - Erste Steckdose: **switch.ts011f_steckdose_gelb**
   - Verständlicher Name: **Diele Steckdose Gelb**

   Mit **Absenden** bestätigen.

### Weitere Steckdosen
Einstellungen › Geräte & Dienste › **Kurzzeitwecker** › **Steckdose hinzufügen**.
Steckdose aus der Liste wählen, Namen eingeben, Absenden. Jede Steckdose
steht danach als eigener Eintrag auf der Seite der Integration:
- **Ändern/Umbenennen:** Zahnrad neben der Steckdose
- **Entfernen:** ⋮ neben der Steckdose › Löschen

Jeder Name und jede Steckdose kann nur einmal vorkommen. Erlaubt sind
`switch`, `light`, `fan` und `input_boolean`.

### Anzahl der Wecker ändern
Seite der Integration › **Konfigurieren** › Anzahl Wecker (1 bis 10).
Verringern geht nur, wenn kein Wecker mit höherer Nummer läuft.

## 4. Dashboard-Karte
Dashboard öffnen › Stift oben rechts › **+ Karte hinzufügen** › ganz unten
**Manuell** › den Inhalt von `dashboard/kurzzeitwecker_karte.yaml` einfügen ›
Speichern. Die Karte passt sich jeder Anzahl Wecker an.

Bedienung:
1. **Steckdose** wählen (nur freie werden angeboten)
2. **Stunden** und **Minuten** einstellen
3. **STARTEN**. Ist etwas nicht in Ordnung (keine Dauer, alle Wecker belegt,
   Steckdose nicht erreichbar), erscheint ein Hinweis und die Zeile „Meldung“.
4. Die Tabelle **Laufende Wecker** zeigt Steckdose, Start, Ende, „läuft seit“
   und Restzeit (aktualisiert jede Minute).
5. Vorzeitig beenden: unten den Wecker wählen › **BEENDEN**.

## 5. Verhalten
| Ereignis | Reaktion |
|---|---|
| Start | erster freier Wecker wird belegt, Steckdose geht an |
| Zeit abgelaufen | Steckdose aus, Wecker frei |
| Beenden-Knopf / Dienst | wie abgelaufen |
| Steckdose von Hand ausgeschaltet (10 s aus) | Wecker endet, Steckdose bleibt aus |
| Steckdose geht beim Start nicht an | Wecker wird nach 10 s wieder frei |
| HA-Neustart, Wecker läuft noch | läuft weiter (Zustand in `.storage`) |
| HA-Neustart, Wecker während des Ausfalls abgelaufen | 30 s nach dem Start: Steckdose aus |
| Steckdose wird gelöscht, während sie läuft | Wecker läuft zu Ende |

## 6. Entitäten
Alle gehören zum Gerät **Kurzzeitwecker** (N = Nummer des Weckers):

| Entität | Zweck |
|---|---|
| `select.kurzzeitwecker_steckdose` | freie Steckdose wählen |
| `number.kurzzeitwecker_stunden`, `number.kurzzeitwecker_minuten` | Dauer |
| `button.kurzzeitwecker_starten` | Wecker starten |
| `select.kurzzeitwecker_laufender_wecker`, `button.kurzzeitwecker_beenden` | Wecker vorzeitig beenden |
| `sensor.kurzzeitwecker_meldung` | letzte Rückmeldung |
| `sensor.kurzzeitwecker_uebersicht` | Anzahl laufender Wecker, Details als Attribute |
| `sensor.kurzzeitwecker_wecker_N` | Name der Steckdose oder „frei“ |
| `sensor.kurzzeitwecker_wecker_N_start` / `_ende` | Zeitpunkte (Anzeige in Lokalzeit) |
| `sensor.kurzzeitwecker_wecker_N_laufzeit` / `_restzeit` | „h:mm h“, alle 30 s aktualisiert |
| `button.kurzzeitwecker_wecker_N_stoppen` | genau diesen Wecker beenden |

Tipp: Eine Entitäten-Zeile mit `format: total` für `sensor.kurzzeitwecker_wecker_N_ende`
zählt die Restzeit im Dashboard sekundengenau herunter.

## 7. Dienste (für Automationen und Skripte)
```yaml
action: kurzzeitwecker.starten
data:
  steckdose: switch.ts011f_steckdose_gelb
  minuten: 45
response_variable: ergebnis   # optional, enthält {"wecker": <Nummer>}
```
```yaml
action: kurzzeitwecker.beenden
data:
  wecker: 1
```

## 8. Logs ansehen
Der Kurzzeitwecker schreibt ins HA-Log unter `custom_components.kurzzeitwecker`:
- **ERROR:** Steckdose nicht erreichbar, Schalten fehlgeschlagen
- **WARNING:** abgelehnter Start, Aufräumen nach Neustart
- **INFO:** Laden der Integration (mit Version), Start und Ende jedes Weckers
- **DEBUG:** Ablauf von Zeitgebern, Prüfungen nach dem Start

Ansehen: **Einstellungen › System › Protokolle** (nach „kurzzeitwecker“ filtern).
Stufe einstellen, entweder dauerhaft in `configuration.yaml`:
```yaml
logger:
  default: warning
  logs:
    custom_components.kurzzeitwecker: info   # debug | info | warning | error
```
oder vorübergehend: Seite der Integration › ⋮ › **Debug-Protokollierung aktivieren**.

`update.sh` protokolliert zusätzlich unter dem Kennzeichen `kurzzeitwecker-update`
(im Terminal sichtbar).

## 9. Entfernen
Seite der Integration › ⋮ › **Löschen**, dann den Ordner
`/config/custom_components/kurzzeitwecker` löschen (bzw. im Marketplace deinstallieren) und
HA neu starten.

<!-- ha-marketplace:exclude-start -->
## 10. Für Entwickler
- Aufbau: `custom_components/kurzzeitwecker/` (Integration), `hacs.json`
  (Metadaten für den Marketplace), `brand/` (Symbol), `translations/de.json`
  und `en.json` (vollständig), `.github/workflows/validate.yml` (hassfest und
  Marketplace-Prüfung bei jedem Push).
- Version: `version` in `manifest.json` = `VERSION` in `const.py`, Release-Tag `v<version>`.
<!-- ha-marketplace:exclude-end -->

## Lizenz
MIT, siehe [LICENSE](LICENSE).
