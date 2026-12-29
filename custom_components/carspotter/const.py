"""Constants for CarSpotter."""

from datetime import timedelta

DOMAIN = "carspotter"

CONF_PLUG = "plug_entity"
CONF_POWER = "power_entity"
CONF_ENERGY = "energy_entity"
CONF_PRICE = "price_entity"
CONF_COST = "cost_entity"

SUBENTRY_VEHICLE = "vehicle"
CONF_SOC = "soc_entity"
CONF_CAR_PLUG = "car_plug_entity"
CONF_CAR_CHARGING = "car_charging_entity"
CONF_TRACKER = "tracker_entity"
CONF_CAPACITY = "capacity_kwh"
CONF_MAX_KW = "max_kw"
CONF_COLOR = "color"
CONF_HINTS_FOR = "hints_for"
CONF_HINTS_AGAINST = "hints_against"
CONF_ARCHIVED = "archived"

COLORS = ("#bf5af2", "#0091ff", "#30d158", "#ff9230", "#ff375f", "#3cd3fe", "#ffd60a")
GUEST = "guest"
# Integration that knows the address of a go-e wallbox.
GOE = "goecharger_api2"
# Words the select and the charging logic use for something else.
RESERVED_NAMES = {"automatic", "guest", "none", "gast", "automatisch", "keins"}

# Signals for the user's own charging logic.
EVENT_IDENTIFIED = "carspotter_identified"
EVENT_QUESTION = "carspotter_question"
EVENT_FINISHED = "carspotter_finished"
EVENT_ASSIGNED = "carspotter_assigned"

CARD_URL = "/carspotter/carspotter-card.js"

# From this probability on, a guess counts as certain enough to be booked.
CERTAIN = 0.85
# Above this power the wallbox is considered to be charging (kW).
CHARGING_KW = 0.5
# Sessions below this energy are only replugged cables (kWh).
EMPTY_KWH = 0.05
# Ask not before the cars had a fair chance to report.
ASK_AFTER_KWH = 1.0
ASK_AFTER = timedelta(minutes=10)
ASK_AT_MOST = timedelta(days=7)

# Cars often report a little earlier than the wallbox.
HEAD_START = timedelta(minutes=5)
# The last meter reading may arrive after the cable was pulled.
GRACE = timedelta(seconds=20)
# After a quick swap the first reading still belongs to the car before.
SWAP = timedelta(seconds=15)
# Nobody swaps two cables this quickly, it is a blinking sensor.
BLINK = timedelta(seconds=5)
# A car that is unplugged may say so before the wallbox does.
LAST_WORD = timedelta(minutes=3)
# Longer gaps without us watching cannot be booked on one session.
MAX_GAP = timedelta(hours=24)
# Sleeping cars report their new battery level days later.
LATE_SOC = timedelta(days=5)
# Late battery news arrive in steps, all of them belong together.
LATE_STEPS = timedelta(minutes=10)
# How long an empty session waits for a report of the charging logic.
KEEP_EMPTY = timedelta(hours=1)
# A power reading that lasts this long is no spike.
STEADY = timedelta(seconds=20)
RISE_PAUSE = timedelta(hours=2)
# Wallboxes may report "unplugged" for a moment while Home Assistant starts.
SETTLE_SECONDS = 120
SAVE_SECONDS = 300
TICK = timedelta(seconds=60)
