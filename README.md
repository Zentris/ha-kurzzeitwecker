# Kurzzeitwecker für Steckdosen (Home-Assistant-Integration)

Version: 3.2.1 · Voraussetzung: Home Assistant 2026.12 oder neuer
(getestet mit Core 2026.12.2 und Frontend 20261125.5)

Schaltet eine Steckdose für eine einstellbare Zeit (1 Minute bis 12 Stunden)
ein und danach automatisch wieder aus. **Jede Steckdose hat ihren eigenen
Wecker** und erscheint in Home Assistant als eigenes Gerät mit verständlichem
Namen. Alle Steckdosen können gleichzeitig laufen. Gestartet wird mit einem
Tipp auf eine Schnellwahl (5, 10, 15, 30, 60 min) oder mit einer eigenen
Dauer. Bei Start und Ende kann eine Nachricht verschickt werden (z. B. per
WhatsApp oder an die Handy-App).

**Neu in 3.0.0:** keine Auswahlliste und keine „Anzahl Wecker“ mehr. Jede
Steckdose hat ihre eigenen Knöpfe und Anzeigen, die du frei im Dashboard
anordnen kannst. Wer von 2.x kommt, liest zuerst Abschnitt 1.

---

## 1. Umstieg von 2.x
Das Update übernimmt Steckdosen, Namen und laufende Wecker automatisch.
Danach:
1. Die alte Dashboard-Karte löschen. Ihre Entitäten (`select.kurzzeitwecker_…`,
   `sensor.kurzzeitwecker_wecker_1…`, `button.kurzzeitwecker_starten` usw.)
   gibt es nicht mehr.
2. Die neuen Karten aus Abschnitt 5 einfügen.
3. Automationen mit `kurzzeitwecker.beenden` anpassen: statt `wecker: 1` jetzt
   `steckdose: switch.…` (Abschnitt 8).

Bleiben gibt es: `sensor.kurzzeitwecker_meldung` und
`sensor.kurzzeitwecker_uebersicht` (das Attribut `laufend` ist jetzt eine Liste).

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
2. Bei einem Update den alten Inhalt dieses Ordners vorher löschen. Dann den
   **Inhalt** von `kurzzeitwecker-3.2.1.zip` in
   `/config/custom_components/kurzzeitwecker/` kopieren. Danach muss es
   die Datei `/config/custom_components/kurzzeitwecker/manifest.json` geben.
3. **Einstellungen › System › Neu starten**

Mit dem Add-on „Terminal & SSH“ geht das auch per Befehl (ZIP vorher nach
`/config/www` oder `/share` hochladen):
```bash
mkdir -p ~/pakete && unzip kurzzeitwecker-3.2.1.zip -d ~/pakete/kurzzeitwecker-3.2.1
~/pakete/kurzzeitwecker-3.2.1/update.sh -d /config/custom_components/kurzzeitwecker --dry-run
~/pakete/kurzzeitwecker-3.2.1/update.sh -d /config/custom_components/kurzzeitwecker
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
3. Im Formular steht schon die erste Steckdose
   **switch.ts011f_steckdose_gelb** mit dem Namen **Diele Steckdose Gelb**.
   Mit **Absenden** bestätigen.

### Weitere Steckdosen
Einstellungen › Geräte & Dienste › **Kurzzeitwecker** › **Steckdose hinzufügen**.
Steckdose aus der Liste wählen, Namen eingeben, Absenden. Jede Steckdose
steht danach als eigener Eintrag auf der Seite der Integration und als
eigenes Gerät:
- **Ändern/Umbenennen:** Zahnrad neben der Steckdose. Die Entitäts-IDs
  bleiben dabei gleich. Die Steckdose selbst lässt sich nur tauschen, wenn
  ihr Wecker gerade nicht läuft.
- **Entfernen:** ⋮ neben der Steckdose › Löschen. Läuft ihr Wecker, wird die
  Steckdose ausgeschaltet.

Jeder Name und jede Steckdose kann nur einmal vorkommen. Erlaubt sind
`switch`, `light`, `fan` und `input_boolean`.

### Schnellwahl und Benachrichtigungen
Seite der Integration › **Konfigurieren**:

| Feld | Bedeutung |
|---|---|
| Schnellwahl-Zeiten | Für jede Zeit bekommt jede Steckdose einen Knopf (Vorgabe 5, 10, 15, 30, 60 min; eigene Werte eintippen, höchstens 8). |
| Benachrichtigen bei | Start (auch beim Neu stellen) und/oder Ende |
| Benachrichtigungs-Aktionen | z. B. `notify.whatsapp_message_zu_ralf_senden`, `notify.mobile_app_<handy>`. Die Liste zeigt alle vorhandenen. |
| Benachrichtigungs-Entitäten | `notify.*`-Entitäten (neue Art, über `notify.send_message`, Titel „Kurzzeitwecker“) |
| ntfy-Themen | notify-Entitäten der ntfy-Integration, z. B. `notify.alles`. Sie bekommen die Nachricht über `ntfy.publish` mit Tags und Priorität. Nicht zusätzlich als Benachrichtigungs-Entität wählen, sonst kommt sie doppelt. |
| ntfy-Tags bei Start / bei Ende | Tags für die ntfy-App. Emoji-Kurznamen werden zu Symbolen (`electric_plug` 🔌, `hourglass_flowing_sand` ⏳, `white_check_mark` ✅), andere Wörter erscheinen als Text-Tag. Eigene eintippen und mit Enter übernehmen. Vorgabe: Start 🔌 ⏳, Ende ✅. |
| ntfy-Priorität | 1 (minimal) bis 5 (maximal), Vorgabe 3 |

So sehen die Nachrichten aus:
```
* 19.12.26 18:00 Kurzzeitwecker: Diele Steckdose Gelb eingeschaltet für 30 min (bis 18:30 Uhr)
* 19.12.26 18:10 Kurzzeitwecker: Diele Steckdose Gelb neu gestellt auf 1 h (bis 19:10 Uhr)
* 19.12.26 19:10 Kurzzeitwecker: Diele Steckdose Gelb ausgeschaltet nach 1 h 10 min (abgelaufen)
```
Weitere Wege gehen über eigene Automationen mit den Ereignissen aus
Abschnitt 8.

## 4. Entitäten je Steckdose
Beispiel für „Diele Steckdose Gelb“ (Kennung `diele_steckdose_gelb`, wird
beim Anlegen aus dem Namen gebildet):

| Entität | Zweck |
|---|---|
| `sensor.kzw_diele_steckdose_gelb_status` | Bereit / Läuft / Nicht erreichbar |
| `button.kzw_diele_steckdose_gelb_5_min` … `_60_min` | Schnellwahl: startet sofort. Läuft der Wecker schon, wird er auf die neue Zeit (ab jetzt) umgestellt. |
| `number.kzw_diele_steckdose_gelb_eigene_dauer` | eigene Dauer in Minuten (1 bis 720), bleibt gespeichert |
| `button.kzw_diele_steckdose_gelb_start` | startet mit der eigenen Dauer |
| `button.kzw_diele_steckdose_gelb_stopp` | beendet den Wecker, Steckdose aus |
| `sensor.kzw_diele_steckdose_gelb_start` / `_ende` | Zeitpunkte (Anzeige in Lokalzeit) |
| `sensor.kzw_diele_steckdose_gelb_laufzeit` / `_restzeit` | Minuten, Anzeige z. B. „1 h 5 min“, alle 30 s aktualisiert |

Zentral (Gerät „Kurzzeitwecker“): `sensor.kurzzeitwecker_meldung` (letzte
Rückmeldung) und `sensor.kurzzeitwecker_uebersicht` (Anzahl laufender Wecker,
Attribut `laufend`).

Die Geräteseite jeder Steckdose (Einstellungen › Geräte & Dienste › Geräte)
zeigt alle ihre Entitäten und ihre Aktivität.

## 5. Dashboard
Jede Entität lässt sich einzeln überall im Dashboard verwenden, z. B. nur
die Restzeit als Kachel in der Diele. Zum Start gibt es Vorlagen im Ordner
`dashboard/`. Einfügen: Dashboard › Stift › **+ Karte hinzufügen** › ganz
unten **Manuell** › Inhalt einfügen › Speichern.

| Datei | Inhalt |
|---|---|
| `steckdose_karte.yaml` | Karte für **eine** Steckdose: Kopf mit Status, fünf Schnellwahl-Knöpfe, eigene Dauer mit Start/Stopp, während des Laufs Start, Ende, Laufzeit, Restzeit. Für weitere Steckdosen kopieren und `kzw_diele_steckdose_gelb` ersetzen. |
| `uebersicht_karte.yaml` | Tabelle aller laufenden Wecker |
| `verlauf_karte.yaml` | Verlauf (Aktivität) |

Ohne YAML: Dashboard › Stift › **+ Karte hinzufügen** › Reiter **Nach
Entität**, nach `kzw_` suchen, gewünschte Entitäten anhaken. HA schlägt
dann passende Karten vor. Reihenfolge, Namen und Symbole änderst du im
Karteneditor.

Hinweis zur Aktivitätskarte: Dort die **Entitäten** auswählen, nicht nur
das Gerät, sonst bleibt sie leer.

## 6. Bedienung
- **Schnellwahl** tippen: die Steckdose geht sofort an.
- **Eigene Dauer** eintragen, dann **Start**.
- **Stopp** beendet vorzeitig.
- Ein Tipp auf eine Schnellwahl während des Laufs stellt den Wecker neu
  (z. B. „noch 15 min ab jetzt“).
- Geht etwas nicht (Steckdose nicht erreichbar, kein Wecker zum Stoppen),
  erscheint unten ein Hinweis.

## 7. Verhalten
| Ereignis | Reaktion |
|---|---|
| Start | Steckdose geht an, Nachricht „eingeschaltet“ |
| Zeit abgelaufen | Steckdose aus, Nachricht „ausgeschaltet … (abgelaufen)“ |
| Stopp-Knopf / Dienst | wie abgelaufen, Grund „gestoppt“ |
| Steckdose von Hand ausgeschaltet (10 s aus) | Wecker endet, Steckdose bleibt aus |
| Steckdose geht beim Start nicht an | Wecker endet nach 10 s („ließ sich nicht einschalten“) |
| HA-Neustart, Wecker läuft noch | läuft weiter (Zustand in `.storage`) |
| HA-Neustart, Wecker während des Ausfalls abgelaufen | 30 s nach dem Start: Steckdose aus |
| Steckdose wird gelöscht, während sie läuft | Steckdose aus, Wecker endet |

## 8. Dienste und Ereignisse (für Automationen)
```yaml
action: kurzzeitwecker.starten
data:
  steckdose: switch.ts011f_steckdose_gelb
  minuten: 45
```
```yaml
action: kurzzeitwecker.beenden
data:
  steckdose: switch.ts011f_steckdose_gelb
```
Ereignisse (Auslöser-Typ „Ereignis“):
- `kurzzeitwecker_gestartet`: `steckdose`, `name`, `minuten`, `start`, `ende`, `neu_gestellt`
- `kurzzeitwecker_beendet`: `steckdose`, `name`, `grund`, `start`, `laufzeit_minuten`

Beispiel für eine eigene ntfy-Nachricht (nur nötig, wenn die eingebaute nicht reicht):
```yaml
triggers:
  - trigger: event
    event_type: kurzzeitwecker_beendet
actions:
  - action: ntfy.publish
    target:
      entity_id: notify.alles
    data:
      message: "{{ trigger.event.data.name }} ist aus ({{ trigger.event.data.grund }})"
```

## 9. Logs ansehen
Der Kurzzeitwecker schreibt ins HA-Log unter `custom_components.kurzzeitwecker`:
- **ERROR:** Steckdose nicht erreichbar, Schalten fehlgeschlagen
- **ERROR:** außerdem: Benachrichtigung fehlgeschlagen
- **WARNING:** abgelehnter Start, Aufräumen nach Neustart, Benachrichtigungs-Aktion fehlt
- **INFO:** Laden der Integration (mit Version), Start, Neu stellen und Ende jedes Weckers, Umstieg von 2.x
- **DEBUG:** Ablauf von Zeitgebern, Prüfungen nach dem Start, gesendete Benachrichtigungen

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

## 10. Entfernen
Seite der Integration › ⋮ › **Löschen**, dann den Ordner
`/config/custom_components/kurzzeitwecker` löschen (bzw. im Marketplace deinstallieren) und
HA neu starten.

<!-- ha-marketplace:exclude-start -->
## 11. Für Entwickler
- Aufbau: `custom_components/kurzzeitwecker/` (Integration), `hacs.json`
  (Metadaten für den Marketplace), `brand/` (Symbol), `dashboard/` (Beispielkarten), `translations/de.json`
  und `en.json` (vollständig), `.github/workflows/validate.yml` (hassfest und
  Marketplace-Prüfung bei jedem Push).
- Version: `version` in `manifest.json` = `VERSION` in `const.py` = Release-Tag (ohne „v“, z. B. `3.0.0`).
<!-- ha-marketplace:exclude-end -->

## Lizenz
MIT, siehe [LICENSE](LICENSE).
