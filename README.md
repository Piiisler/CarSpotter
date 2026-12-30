<p align="center"><img src="custom_components/carspotter/brand/icon@2x.png" width="120" alt="CarSpotter Logo"></p>

<h1 align="center">CarSpotter</h1>

<p align="center"><b>Deutsch</b> · <a href="README.en.md">English</a></p>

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
**Du brauchst:** Home Assistant ab Version 2026.11 und eine Wallbox, die in Home Assistant drei Dinge meldet: Kabel steckt, Ladeleistung und Energiezähler.

[![CarSpotter im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Piiisler&repository=CarSpotter&category=integration)

1. **Installieren.** Auf den Knopf oben tippen oder unter **Einstellungen → Marketplace → Über Link hinzufügen** `Piiisler/CarSpotter` eintragen. Danach Home Assistant neu starten.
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
- [Änderungen je Version](CHANGELOG.md)

## Fehler, Wünsche, Feedback
[**Hier melden**](https://github.com/Piiisler/CarSpotter/issues/new/choose) und aussuchen, was passt. Du brauchst nur ein kostenloses GitHub-Konto. Den Link findest du auch in der Karte unter **Autos verwalten**.

Bei Fehlern hilft die Diagnose: **Einstellungen → Geräte & Dienste → CarSpotter → drei Punkte → Diagnose herunterladen**. Namen von Autos und Entitäten stehen nicht darin, Ladezeiten, Kilowattstunden und Kosten der letzten zehn Ladungen schon.

---
Geprüft mit Home Assistant 2026.12 · [MIT-Lizenz](LICENSE)
