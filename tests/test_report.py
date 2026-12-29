"""The wallbox's own report. Form as go-e delivers it, all numbers invented."""
import logging
from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.carspotter.history import _iso
from custom_components.carspotter.manager import Session
from custom_components.carspotter.report import ReportError, _ticket, by_power, merge, read, shares, unexplained, usual_power

from .helpers import box, charge
from .test_card_api import fresh

T0 = datetime(2026, 3, 1, tzinfo=UTC).timestamp()
LINK = "https://data.v3.go-e.io/export?e=SECRET"
JSON = "https://data.v3.go-e.io/api/v1/direct_json?e=SECRET"


def row(h, hours, kwh, kw, **more):
    return {"startUnix": (T0 + h * 3600) * 1000, "endUnix": (T0 + (h + hours) * 3600) * 1000, "energy": kwh, "max_power": kw, "still_running": False, **more}


def stay(h, hours, kwh, kw): return read({"data": [row(h, hours, kwh, kw)]})[0]


def block(h, hours, kwh, car=None, answer=None, cost=None):
    return Session(_iso(T0 + h * 3600), _iso(T0 + (h + hours) * 3600), kwh, cost=cost, imported=True, finished=True, guess=car, probability=0.95 if car else 0, answer=answer)


def history():
    """Three clear stays each: A draws 10.8 kW, B 9.8."""
    b = [block(24 * i, 2, 20, "AB"[i % 2], cost=6) for i in range(6)]
    s = [stay(24 * i - 0.1, 10, 20, 10.8 if i % 2 == 0 else 9.8) for i in range(6)]
    return b, s


def test_read_skips_broken_and_running_rows():
    rows = [row(5, 1, 9, 11), row(1, 1, 8, None), row(9, 1, 5, 11, still_running=True), row(20, 0, 5, 11), row(30, 1, "x", 11), row(40, 1, 0.01, 11), None,
            {"startUnix": 1e300, "endUnix": 2e300, "energy": 4}]
    s = read({"columns": [], "data": rows})
    assert [(x.energy_kwh, x.peak_kw) for x in s] == [(8, 0), (9, 11)] and all(x.exact and x.imported and x.finished for x in s)
    assert read({"data": []}) == []
    for bad in (None, [], {"data": 5}, {"data": [{"a": 1}]}):
        with pytest.raises(ReportError): read(bad)


def test_only_go_e_is_asked():
    assert str(_ticket(LINK)) == JSON
    for bad in (None, 5, "", "http://data.v3.go-e.io/export?e=1", "https://evil.example/export?e=1", "https://go-e.io.evil.example/?e=1", "https://evilgo-e.io/?e=1", "https://data.v3.go-e.io/export"):
        assert _ticket(bad) is None, bad


def test_stay_inherits_car_money_and_exact_times():
    b, s = history(); out, n = merge(b, s, "AB")
    assert n == 6 and [x.vehicle for x in out] == list("ABABAB") and all(x.cost == 6 and x.exact for x in out)
    assert usual_power(out) == {"A": 10.8, "B": 9.8}


def test_two_cars_in_one_block_are_split():
    b, s = history()
    b.append(block(200, 5, 48, answer="A", cost=12)); s += [stay(200, 2.4, 24, 9.85), stay(202.6, 2.3, 24, 10.85)]
    out, _ = merge(b, s, "AB"); one, two = out[-2:]
    assert (one.vehicle, one.guess, two.vehicle, two.guess) == (None, "B", None, "A")  # only suggested
    assert one.cost == two.cost == 6 and one.probability == 0.8 and one.reasons == {"B": ["usual_power"]}


def test_replugging_the_same_car_keeps_the_answer():
    b, s = history()
    b.append(block(200, 5, 48, answer="A")); s += [stay(200, 2.4, 24, 10.8), stay(202.6, 2.3, 24, 10.85)]
    assert [x.answer for x in merge(b, s, "AB")[0][-2:]] == ["A", "A"]


def test_power_corrects_own_guess_but_never_the_user():
    b, s = history()
    b += [block(200, 2, 20, "A"), block(230, 2, 20, answer="A")]; s += [stay(200, 3, 20, 9.8), stay(230, 3, 20, 9.8)]
    out, _ = merge(b, s, "AB")
    assert (out[-2].vehicle, out[-2].guess) == (None, "B") and out[-1].answer == "A"


def test_throttled_or_similar_cars_get_no_suggestion():
    usual = {"A": 10.8, "B": 9.8}
    assert by_power(4.2, usual, "AB") is None and by_power(10.3, usual, "AB") is None
    assert by_power(11, {"A": 11, "B": 10.9}, "AB") is None
    assert by_power(11, usual, "ABC") is None  # C was never seen charging
    assert by_power(11, {"A": 11}, "A") is None and by_power(0, usual, "AB") is None


def test_nothing_gets_lost():
    b, s = history()
    b += [block(200, 2, 20, "A", cost=5), block(230, 4, 40, "B", cost=10)]; s += [stay(230, 2, 25, 9.8)]
    kwh, money = sum(x.energy_kwh for x in b), sum(x.cost for x in b)
    out, _ = merge(b, s, "AB")
    assert out[-3].start == b[-2].start and not out[-3].exact  # a gap in the report
    assert sum(x.energy_kwh for x in out) == kwh
    assert sum(x.cost for x in out) == pytest.approx(money)
    again, n = merge(out, s, "AB"); assert n == 0 and again == out


def test_several_phases_of_one_long_stay():
    b = [block(0, 1, 5, answer="A", cost=1), block(10, 1, 5, answer="A", cost=2), block(20, 1, 5)]
    out, _ = merge(b, [stay(0, 11, 10, 11), stay(19, 5, 5, 11)], "AB")
    assert len(out) == 2 and (out[0].answer, out[0].cost) == ("A", 3) and out[1].vehicle is None


@pytest.fixture
async def goe(hass):
    """A go-e integration owns the plug of the wallbox."""
    e = MockConfigEntry(domain="goecharger_api2", data={"host": "192.0.2.7"}); e.add_to_hass(hass)
    er.async_get(hass).async_get_or_create("binary_sensor", "goecharger_api2", "x", suggested_object_id="box", config_entry=e)
    return e


async def test_from_the_button_to_the_history(hass, hass_ws_client, goe, entry, freezer, aioclient_mock):
    m = entry.runtime_data; now = datetime.now(UTC).timestamp()
    aioclient_mock.get("http://192.0.2.7/api/status", json={"dll": LINK})
    ms = lambda h: (now + h * 3600) * 1000
    rows = [{"startUnix": ms(-50), "endUnix": ms(-40), "energy": 20, "max_power": 11}, {"startUnix": ms(-1), "endUnix": ms(5), "energy": 9, "max_power": 11}]
    aioclient_mock.get(JSON, json={"data": rows})
    m.replace_imported([Session(_iso(now - 49 * 3600), _iso(now - 47 * 3600), 20, imported=True, finished=True, answer="A")])
    await charge(hass, freezer, 109); live = m.sessions[-1]
    card = await fresh(hass, hass_ws_client, entry); assert card.last["report"]
    msg = await card.call("report"); assert msg["success"] and msg["result"] == {"count": 1, "open": 0}
    assert len(m.sessions) == 2 and m.sessions[0].exact and m.sessions[0].answer == "A" and m.sessions[1] is live
    assert (await card.call("report"))["result"]["count"] == 0
    # The estimate from the statistics must not come back.
    found = [Session(_iso(now - 90 * 3600), _iso(now - 88 * 3600), 7, imported=True, finished=True), Session(_iso(now - 49 * 3600), _iso(now - 47 * 3600), 20, imported=True, finished=True)]
    m.replace_imported(unexplained(found, shares(found, m.sessions[:1])))
    assert [round(s.energy_kwh) for s in m.sessions] == [7, 20, 9]


async def test_statistics_only_fill_the_gaps_of_the_report(hass, entry):
    """Hourly energy that the report already explains must not be counted twice."""
    m = entry.runtime_data
    m.replace_earlier([stay(0, 3, 20, 10.8), stay(30, 3, 20, 9.8)])
    found = [block(0, 2, 20, "A"), block(29, 5, 45, cost=9), block(60, 2, 7)]
    exact = [s for s in m.sessions if s.exact]
    m.replace_imported(unexplained(found, shares(found, exact)), found[0].begin)
    assert [s.energy_kwh for s in m.sessions] == [20, 25, 20, 7] and m.sessions[1].cost == 5


async def test_imported_sessions_do_not_touch_the_hit_rate(hass, entry):
    m = entry.runtime_data
    m.replace_earlier([block(0, 2, 20, "A", answer="B")]); assert m.hit_rate is None


async def test_errors_never_show_the_link(hass, hass_ws_client, goe, entry, aioclient_mock):
    said = []; ear = logging.Handler(); ear.emit = lambda r: said.append(r.getMessage()); logging.getLogger("custom_components").addHandler(ear)
    card = await fresh(hass, hass_ws_client, entry)
    aioclient_mock.get("http://192.0.2.7/api/status", status=404)
    assert (await card.call("report"))["error"]["code"] == "no_link"
    class Running: data = {"dll": LINK}  # with a password the integration knows it
    hass.data["goecharger_api2"] = {goe.entry_id: Running()}
    for answer in ({"status": 500}, {"exc": TimeoutError()}, {"text": "<html>"}, {"json": {"error": "x"}}):
        aioclient_mock.clear_requests(); aioclient_mock.get("http://192.0.2.7/api/status", status=404); aioclient_mock.get(JSON, **answer)
        msg = await card.call("report"); assert msg["error"]["code"] == "no_report", answer
        assert "SECRET" not in str(msg)
    logging.getLogger("custom_components").removeHandler(ear); assert "SECRET" not in "".join(said)


async def test_other_wallboxes_do_not_offer_it(hass, hass_ws_client, entry):
    card = await fresh(hass, hass_ws_client, entry); assert card.last["report"] is False
    assert (await card.call("report"))["error"]["code"] == "no_link"


async def test_stored_and_loaded_again(hass, entry):
    assert Session.load({"start": _iso(T0), "exact": True, "imported": True}).exact and not Session.load({"start": _iso(T0)}).exact
