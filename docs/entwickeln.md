# CarSpotter weiterentwickeln

[Zurück zur Anleitung](../README.de.md)

```bash
pip install -r requirements_test.txt
pytest -q
```

| Datei | Aufgabe |
|---|---|
| `engine.py` | die Entscheidung, reines Python ohne Home Assistant |
| `manager.py` | beobachtet Wallbox und Autos, führt das Ladebuch |
| `meter.py` | liest Zähler und erkennt Aussetzer und Neustarts |
| `history.py` | liest frühere Ladungen aus der Statistik ein |
| `report.py` | liest den Ladebericht einer go-e ein |
| `discover.py` | findet Autos und Wallboxen unter deinen Geräten |
| `config_flow.py` | geführte Einrichtung |
| `services.py`, `api.py` | Anschluss für Ladelogik und Karte |
| `www/carspotter-card.js` | die Dashboard-Karte |

Alle Namen, Zahlen und Bilder in diesem Repo sind erfunden. Bitte halte das bei Änderungen so.
