<p align="center"><img src="custom_components/carspotter/brand/icon@2x.png" width="120" alt="CarSpotter Logo"></p>

<h1 align="center">CarSpotter</h1>

<p align="center"><b>Mehrere E-Autos, eine Wallbox: Wer lädt gerade, und was hat es gekostet?</b></p>

CarSpotter ist eine Integration für Home Assistant. Sie erkennt, welches deiner Autos am Kabel hängt, und führt für jedes ein eigenes Ladebuch mit kWh und Kosten. Ganz ohne Ladekarte und ohne dass jemand etwas eintippt.

<p align="center"><img src="docs/bilder/uebersicht.png" width="360" alt="Karte mit Monatsübersicht, Balken je Tag und Ladungen je Auto"></p>

<p align="center"><sub>Alle Autos und Zahlen auf den Bildern sind erfunden.</sub></p>

## Das kann CarSpotter
- 🔎 **Autos erkennen**, zum Beispiel am Akkustand, der beim Laden steigt
- 📒 **Ladebuch führen** mit kWh, Kosten und Akkustand je Auto
- 🙋 **Nachfragen statt raten:** Ist es nicht sicher, bleibt die Ladung offen, bis du antippst, wer es war
- 🕰️ **Frühere Ladungen einlesen** aus der Statistik von Home Assistant
- 🔌 **Deine Ladelogik füttern**, etwa damit nur so viel geladen wird, wie das Auto braucht

CarSpotter beobachtet nur. Es startet, stoppt und verändert keine Ladung.

## In 4 Schritten startklar
**Du brauchst:** Home Assistant ab Version 2026.10 und eine Wallbox, die in Home Assistant drei Dinge meldet: Kabel steckt, Ladeleistung und Energiezähler.

1. **Kopieren.** Lege den Ordner `custom_components/carspotter` in deinen Ordner `config/custom_components` und starte Home Assistant neu.
2. **Wallbox wählen.** Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **CarSpotter** suchen. Es zeigt dir gefundene Wallboxen und füllt den Rest aus.
3. **Autos hinzufügen.** Beim neuen Eintrag auf **Auto hinzufügen** tippen. Autos aus anderen Integrationen schlägt CarSpotter vor, alle anderen trägst du von Hand ein. Pflicht ist nur der Name.
4. **Karte einbauen.** Im Dashboard **Karte hinzufügen → CarSpotter**. Fertig.

## So sieht es im Alltag aus

| Unklar? Kurz antippen | Autos verwalten |
|:---:|:---:|
| <img src="docs/bilder/zuordnen.png" width="330" alt="Offene Ladung einem Auto zuordnen"> | <img src="docs/bilder/autos.png" width="330" alt="Autos bearbeiten, archivieren und ergänzen"> |

**Auto verkauft?** Archiviere es. Es wird nicht mehr erkannt, sein Verlauf bleibt.

## So erkennt CarSpotter dein Auto
Es sammelt Hinweise wie ein Detektiv. **Sicher ist es erst, wenn das Auto sich während der Ladung selbst verrät** und nichts dagegen spricht:

| Hinweis | Was er bewirkt |
|---|---|
| Der Akku steigt passend zur geladenen Menge, auch wenn das Auto es erst Tage später meldet | ✅ sicher |
| Das Auto meldet neu „eingesteckt“ oder „lädt“ | ✅ sicher |
| Dein eigener Hinweis ist an, zum Beispiel ein Schalter | ✅ sicher |
| Die Ladeleistung passt wie gewohnt zu diesem Auto | 🤔 Vermutung |
| Nur noch dieses Auto kommt infrage | 🤔 Vermutung, es könnte ein Gast sein |
| Das Auto ist unterwegs, nicht eingesteckt oder kann gar nicht so viel laden | ❌ spricht dagegen |

**Tipp:** Je mehr du bei einem Auto einträgst, desto besser klappt es. Am meisten bringen Akkustand, Akkugröße und Standort.

## Frühere Ladungen einlesen
Du findest beides in der Karte unter **Autos verwalten**:

- **Frühere Ladungen einlesen** geht mit jeder Wallbox und nutzt die Statistik von Home Assistant. Die Zeiten sind auf etwa eine Stunde genau.
- **Ladebericht der Wallbox laden** gibt es für go-e, wenn du die Integration [go-e APIv2 Connect](https://github.com/marq24/ha-goecharger-api2) nutzt. Er kennt jede Ladung auf die Sekunde und trennt auch zwei Autos, die kurz nacheinander dran waren.

Am besten erst die Statistik einlesen, dann den Ladebericht. Die Sensoren zählen ab der Installation, ältere Ladungen stehen nur in der Karte.

## Deine Daten bleiben bei dir
CarSpotter arbeitet komplett in deinem Home Assistant und schickt nichts weiter. Die einzige Ausnahme ist der Ladebericht der go-e: Er liegt in der go-e-Cloud und wird nur geholt, wenn du den Knopf drückst. Der Link dorthin wird weder gespeichert noch protokolliert.

## Mehr dazu
- [Mit deiner Ladelogik verbinden](docs/ladelogik.md): Aktionen, Ereignisse und eine fertige Vorlage
- [Weiterentwickeln](docs/entwickeln.md): Aufbau und Tests
- [Fehler melden oder Idee vorschlagen](https://github.com/Piiisler/CarSpotter/issues)

> **Testversion 0.6.** Geprüft mit Home Assistant 2026.10 und 2026.12.

---
*In English: CarSpotter is a Home Assistant integration that works out which of your electric cars is charging at a shared wallbox and keeps energy and cost per car. The user interface is available in English and German, this guide only in German so far.*
