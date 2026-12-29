from datetime import timedelta

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.carspotter.const import DOMAIN

P, W, E = "binary_sensor.box", "sensor.box_kw", "sensor.box_kwh"


def box(hass, plug=None, kw=None, kwh=None):
    if kwh is not None:
        hass.states.async_set(E, kwh, {"unit_of_measurement": "kWh"})
    if kw is not None:
        hass.states.async_set(W, kw, {"unit_of_measurement": "kW"})
    if plug is not None:
        hass.states.async_set(P, plug)


def status(hass, word):
    hass.states.async_set("sensor.a_status", word)


async def wait(hass, freezer, **time):
    freezer.tick(timedelta(**time))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def charge(hass, freezer, kwh, word=None, kw=11):
    """One complete session, the car says `word` after plugging in."""
    box(hass, "on")
    if word:
        status(hass, word)
    box(hass, kw=kw)
    await wait(hass, freezer, seconds=30)
    box(hass, kwh=kwh)
    await hass.async_block_till_done()
    box(hass, kw=0)
    box(hass, "off")
    await wait(hass, freezer, seconds=30)


def val(hass, key):
    hits = [e for e in er.async_get(hass).entities.values() if e.platform == DOMAIN and e.unique_id.endswith(key)]
    assert len(hits) == 1, (key, [h.entity_id for h in hits])
    return hass.states.get(hits[0].entity_id)


def SEL(hass):
    return next(s.entity_id for s in hass.states.async_all("select"))


async def answer(hass, option):
    await hass.services.async_call("select", "select_option", {"entity_id": SEL(hass), "option": option}, blocking=True)
    await hass.async_block_till_done()


async def call(hass, name, **data):
    return await hass.services.async_call("carspotter", name, data, blocking=True, return_response=True)


async def car(hass, entry, which="A", **data):
    """Change a car completely."""
    hass.config_entries.async_update_subentry(entry, entry.subentries[which], data={"name": {"A": "Alpha", "B": "Beta"}[which], **data})
    await hass.async_block_till_done()
