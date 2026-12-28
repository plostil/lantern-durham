"""Forecasts further ahead must use nothing that was not published, and the correction must not reorder squares."""
import json

import numpy as np
import pandas as pd
import pytest

from lantern import ahead, config, improved as im
from lantern.evaluate import flagged, slots
from test_improved import small


def run(cube, base, lead):
    parts = {s: ahead.known(cube, s) for s in range(im.START, base)}
    return ahead.predict(parts, cube.sum(axis=2), ahead.known(cube, base, im.map_squares()), base, lead)


@pytest.mark.parametrize("lead", [1, 4])
def test_nothing_after_the_last_published_month_is_used(lead):
    a, b = small(), small()
    b[22:] = 50  # not yet published when the forecast is made
    assert (run(a, 22, lead) == run(b, 22, lead)).all()


def test_one_month_ahead_is_the_published_model():
    cube = small()
    assert (run(cube, 22, 1) == im.forecasts(cube[:23], 22, 22, 1)[0]).all()


def test_the_time_of_year_is_that_of_the_month_forecast():
    cube = np.zeros((24, im.WIDE * im.HIGH, len(im.TYPES)), np.float32)
    square = im.map_squares()[:1]
    cube[[3, 15], square[0], 0] = 24  # busy in the fourth month of each year
    got = {h: ahead.season(cube, square, h)[0] for h in ahead.LEADS}
    assert max(got, key=got.get) == 4


def test_the_correction_scales_counts_and_keeps_the_order():
    rng = np.random.default_rng(0)
    truth = rng.uniform(.05, 60, 60_000)
    forecast = truth * np.where(truth > 10, .8, 1)
    points = ahead.correction(forecast, rng.poisson(truth))
    fixed = ahead.correct(forecast, points)
    busy = truth > 25
    assert abs(fixed[busy].sum() / truth[busy].sum() - 1) < .05
    assert (np.argsort(fixed, kind="stable") == np.argsort(forecast, kind="stable")).all()
    k = slots(len(truth))
    assert (flagged(fixed, k) == flagged(forecast, k)).all()


def test_a_correction_that_reorders_squares_is_refused():
    with pytest.raises(ValueError):
        ahead.correct([1.0], [[1, 3], [2, 1]])


def test_the_site_shows_the_saved_later_forecasts():
    data = json.loads((config.WEB_DATA / "release.json").read_text())
    f, last = data["forecasts"]["all"], data["version"]["lastMonth"]
    saved = pd.read_csv(config.REPORTS / f"ahead_forecast_from_{last}.csv")
    tests = json.loads((config.REPORTS / "ahead.json").read_text())["tests"]
    assert [data["version"]["forecastMonth"], *f["later"]] == [str(pd.Period(last, "M") + h) for h in ahead.LEADS]
    assert np.allclose(saved["average"], f["average"], atol=1e-4)
    for t in tests:
        shown = f["model"] if t["lead"] == 1 else f["later"][t["month"]]
        raw = saved[f"model_{t['month']}"].to_numpy()
        assert np.allclose(ahead.correct(raw, t["correction"]), shown, atol=6e-4)
        assert (flagged(shown, 41) * flagged(raw, 41)).sum() > 40.5  # the same squares


def test_later_forecasts_leave_out_drugs_weapons_and_sparse_types():
    data = json.loads((config.WEB_DATA / "release.json").read_text())
    months = list(data["forecasts"]["all"]["later"])
    for name, f in data["forecasts"].items():
        assert name not in config.POLICE_LED
        assert list(f["later"]) == months and all(len(v) == config.N_CELLS and min(v) >= 0 for v in f["later"].values())


def test_the_later_tests_support_what_the_site_says():
    """The site recommends the average at every distance. If this fails, rewrite its wording before changing the test."""
    data = json.loads((config.WEB_DATA / "release.json").read_text())
    tests = data["tests"]["learning"]["ahead"]["tests"]
    assert [t["lead"] for t in tests] == list(ahead.LEADS)
    assert [t["verdict"]["result"] for t in tests] == ["tie", "tie", "better", "better", "better", "tie"]
    assert max(t["verdict"]["gap"] for t in tests) < .005  # "less than half a point"
    for t in json.loads((config.REPORTS / "ahead.json").read_text())["tests"]:
        again = im.judge(np.array(t["monthly"]["model"]), np.array(t["monthly"]["average"]))
        assert (again["wins"], again["losses"], again["result"]) == tuple(t["verdict"][k] for k in ("wins", "losses", "result"))
        busiest = t["counts"][0]
        assert abs(busiest["corrected"] - 1) < abs(busiest["model"] - 1)  # or the correction must not be used
