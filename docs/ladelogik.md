# CarSpotter mit deiner Ladelogik verbinden

[Zurück zur Anleitung](../README.de.md)

CarSpotter steuert nichts selbst. Es sagt deinen Automationen aber, welches Auto lädt, wie voll der Akku ist und wie viel noch hineinpasst.

## Ohne YAML
Nimm die Vorlage [`vor_und_nach_dem_laden.yaml`](../blueprints/automation/carspotter/vor_und_nach_dem_laden.yaml): Datei nach `config/blueprints/automation/carspotter/` kopieren, daraus eine Automation erstellen und eintragen, was vor und nach dem Laden passieren soll.

## Mit YAML
**Vor dem Laden** fragen. `wait` wartet höchstens so viele Sekunden auf eine sichere Erkennung:

```yaml
- action: carspotter.identify
  data: {wait: 60, target_soc: 80}
  response_variable: auto
  continue_on_error: true
- if: "{{ auto is defined and auto.certain }}"
  then:
    - action: notify.notify
      data:
        message: "{{ auto.vehicle }} braucht {{ auto.energy_needed_kwh }} kWh"
```

**Nach dem Laden** zurückmelden. Alle Angaben sind freiwillig, sie ersetzen die Werte von CarSpotter:

```yaml
- action: carspotter.report
  data:
    session: "{{ auto.session }}"
    energy_kwh: 12.4
    cost: 3.10
  response_variable: ladung
  continue_on_error: true
```

`session` ist die Kennung aus `identify` oder aus dem Signal. Ohne sie ist die laufende oder gerade beendete Ladung gemeint. Bei mehreren Wallboxen gib `entry_id` an.

`carspotter.assign_open` ordnet alle noch offenen Ladungen eines Zeitraums auf einmal zu, zum Beispiel nach dem Einlesen alter Ladungen. In der Karte geht das monatsweise unter „Offen“.

`carspotter.get_sessions` liefert Ladungen und Summen eines Zeitraums.

| Signal (Ereignis) | Wann |
|---|---|
| `carspotter_identified` | Das Auto steht fest. Kommt nach einer Korrektur noch einmal |
| `carspotter_question` | Nach 10 Minuten oder beim Abstecken ist noch unklar, welches Auto es ist (ab 1 kWh) |
| `carspotter_finished` | Etwa 20 Sekunden nach dem Abstecken, mit Energie und Kosten |
| `carspotter_assigned` | Eine beendete Ladung wurde später zugeordnet oder korrigiert |
