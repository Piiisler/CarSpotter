<p align="center"><img src="custom_components/carspotter/brand/icon@2x.png" width="120" alt="CarSpotter logo"></p>

<h1 align="center">CarSpotter</h1>

<p align="center"><b>English</b> · <a href="README.de.md">Deutsch</a></p>

<p align="center"><b>Several electric cars, one wallbox: who is charging, and what did it cost?</b></p>

CarSpotter is an integration for Home Assistant. It finds out which of your cars is plugged in and keeps a charging book for each one, with kWh and costs. No charging card, nothing to type in.

<p align="center"><img src="docs/bilder/uebersicht.png" width="360" alt="Card with the month, bars per day and sessions per car"></p>

<p align="center"><sub>All cars and numbers in the pictures are invented. The card speaks English and German.</sub></p>

## What it does
- 🔎 **Recognises cars**, for example by the battery level that rises while charging
- 📒 **Keeps a charging book** with kWh, costs and battery level per car
- 🙋 **Asks instead of guessing:** If it is not sure, the session stays open until you tap who it was
- 🕰️ **Reads earlier sessions** from the statistics of Home Assistant
- 🔌 **Feeds your own charging logic**, for example to charge only what the car needs

CarSpotter only watches. It never starts, stops or changes a charging session.

## Ready in 4 steps
**You need:** Home Assistant 2026.11 or newer and a wallbox that reports three things to Home Assistant: cable plugged in, charging power and an energy meter.

[![Open CarSpotter in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Piiisler&repository=CarSpotter&category=integration)

1. **Install.** Use the button above, or enter `Piiisler/CarSpotter` under **Settings → Marketplace → Add from link**. Then restart Home Assistant.
2. **Pick the wallbox.** Go to **Settings → Devices & services → Add integration** and search for **CarSpotter**. It shows the wallboxes it found and fills in the rest.
3. **Add cars.** Tap **Add car** at the new entry. CarSpotter suggests cars from other integrations, all others are entered by hand. Only the name is required.
4. **Add the card.** In your dashboard: **Add card → CarSpotter**. Done.

## In everyday use

| Not sure? Just tap | Manage cars |
|:---:|:---:|
| <img src="docs/bilder/zuordnen.png" width="330" alt="Assign an open session to a car"> | <img src="docs/bilder/autos.png" width="330" alt="Edit, archive and add cars"> |

**Sold a car?** Archive it. It is no longer recognised, its history stays.

## How it recognises your car
It collects clues like a detective. **It is only certain when the car gives itself away during the session** and nothing speaks against it:

| Clue | What it means |
|---|---|
| The battery rises in line with the energy, even if the car reports it days later | ✅ certain |
| The car newly reports “plugged in” or “charging” | ✅ certain |
| Your own hint is on, for example a switch | ✅ certain |
| The charging power is typical for this car | 🤔 a guess |
| Only this car is left | 🤔 a guess, it could be a guest |
| The car is away, not plugged in or cannot charge that much | ❌ speaks against it |

**Tip:** The more you enter for a car, the better it works. Battery level, battery size and location help most.

## Read earlier sessions
You find both in the card under **Manage cars**:

- **Earlier sessions from statistics** works with every wallbox. Times are accurate to about an hour.
- **The report of the wallbox** is available for go-e if you use the integration [go-e APIv2 Connect](https://github.com/marq24/ha-goecharger-api2). It knows every session to the second.

## Your data stays with you
CarSpotter works completely inside your Home Assistant and sends nothing anywhere. The only exception is the go-e report: It lives in the go-e cloud and is only fetched when you press the button. The link to it is neither stored nor logged.

## Bugs, wishes, feedback
[**Tell us here**](https://github.com/Piiisler/CarSpotter/issues/new/choose) and pick what fits. All you need is a free GitHub account. You also find the link in the card under **Manage cars**.

For bugs, the diagnostics help: **Settings → Devices & services → CarSpotter → three dots → Download diagnostics**. They contain no names of cars or entities, but the times, energy and costs of the last ten sessions.

## More
- [Connect your charging logic](docs/ladelogik.md) (German): actions, events and a blueprint
- [Development](docs/entwickeln.md) (German)
- [Changelog](CHANGELOG.md) (German) · [MIT licence](LICENSE)
