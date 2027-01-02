"""Seasonal forecasts must use nothing that was not published, and the rule must behave at its edges."""
import json

import numpy as np
import pandas as pd
import pytest

from lantern import config, improved as im, seasonal as s


def small(months=40):
    """Busy enough squares inside and outside the map for every type, with a yearly pattern."""
    cube = np.zeros((months, im.WIDE * im.HIGH, len(im.TYPES)), np.float32)
    squares = np.r_[im.map_squares()[::20], np.arange(0, im.WIDE * im.HIGH, 900)]
    rate = 2 + np.cos(np.arange(months) * np.pi / 6)
    cube[:, squares] = np.random.default_rng(1).poisson(rate[:, None, None], (months, len(squares), len(im.TYPES)))
    return cube


@pytest.mark.parametrize("version", [s.ML_VERSIONS[0], s.ML_VERSIONS[-1]])
def test_nothing_after_the_last_published_month_is_used(version):
    a, b = small(), small()
    b[34:] = 50  # months 34 on are not yet published when a forecast is made from base 34
    a, b = s.Data(a), s.Data(b)
    for base in (30, 34):
        for lead in s.LEADS:
            for x, y in zip(s.rows(a.areas, a.county, base, lead, a.types), s.rows(b.areas, b.county, base, lead, b.types)):
                assert (x == y).all()
            for k in (10, 300):
                assert (s.season_ratio(*a.county, base, base + lead - 1, k) == s.season_ratio(*b.county, base, base + lead - 1, k)).all()
    one, two = (s.ml_forecasts(d, range(35, 36), [version], jobs=1)[0] for d in (a, b))  # every base is 34 or earlier
    assert (one == two).all()
    assert (s.average_forecast(a, [35]) == s.average_forecast(b, [35])).all()
    assert (s.simple_forecast(a, [35], s.SIMPLE_VERSIONS[-1]) == s.simple_forecast(b, [35], s.SIMPLE_VERSIONS[-1])).all()


def test_the_check_above_would_catch_a_leak():
    a, b = small(), small()
    b[33:] = 50  # one month earlier, which a forecast from base 34 may use
    a, b = s.Data(a), s.Data(b)
    assert not (s.rows(a.areas, a.county, 34, 2, a.types)[0] == s.rows(b.areas, b.county, 34, 2, b.types)[0]).all()


def test_training_targets_come_before_the_forecast():
    d = s.Data(small())
    X, y, w, when = s.examples(d.tiles(2), d.county, 30, d.types)
    assert when.max() == 29 and when.min() >= 13
    assert len(X) == len(y) == len(w) == len(when) and w.min() >= s.FEWEST


def test_areas_cover_every_square_once():
    area = s.area_of_squares()
    assert area.shape == (config.N_CELLS,) and set(area) == set(range(len(config.AREAS)))
    cube = small()
    d = s.Data(cube)
    kept = [im.TYPES.index(t) for t in s.TYPES]
    assert (d.areas[0].sum(axis=1) == cube[:, im.map_squares()][:, :, kept].sum(axis=1)).all()


@pytest.mark.parametrize("km", [1, 2])
def test_tiles_cover_the_county_once(km):
    cube = small(13)
    d = s.Data(cube)
    assert np.allclose(d.tiles(km)[0].sum(axis=1), d.county[0])


@pytest.mark.parametrize("name", ["Drugs", "Possession of weapons", "Other crime"])
def test_some_types_are_refused(name):
    assert name not in s.TYPES
    with pytest.raises(ValueError, match=name):
        s.Data(small(13), ["Burglary", name])


def test_the_seasonal_ratio_finds_a_season_and_shrinks():
    counts = np.tile(np.r_[np.full(11, 10.0), 130.0], 6)[:, None]  # averages 20, and 130 every twelfth month
    middle = s.centred(counts)
    assert np.allclose(middle[6:-6], 20)
    assert s.season_ratio(counts, middle, 72, 71 + 12, 0.001)[0] == pytest.approx(6.5, abs=.01)
    ratios = [s.season_ratio(counts, middle, 72, 71 + 12, k)[0] for k in (1, 30, 1000)]
    assert ratios == sorted(ratios, reverse=True) and ratios[-1] > 1
    assert s.season_ratio(counts, middle, 7, 11, 30)[0] == 1  # no such month seen yet


def test_the_rule_needs_both_parts():
    base = np.ones(48)
    assert s.judge(base, base - .01)["passed"]
    assert not s.judge(base, base)["passed"]
    assert not s.judge(base, base + .01)["passed"]
    half = np.r_[np.full(24, .02), np.zeros(24)]
    assert s.judge(base, base - half)["wins"] == 24 and not s.judge(base, base - half)["passed"]
    swings = np.r_[np.full(30, .01), np.full(18, -.05)]  # wins 30 months but loses more than it gains
    assert not s.judge(base, base - swings)["passed"]
    assert s.LEVEL == pytest.approx(99.545, abs=.001)


def test_ml_must_beat_both_others():
    yes, no = {"passed": True}, {"passed": False}
    assert s.choose(yes, yes, yes) == s.choose(no, yes, yes) == s.ML
    assert s.choose(yes, yes, no) == s.choose(yes, no, yes) == s.SIMPLE
    assert s.choose(no, yes, no) == s.choose(no, no, yes) == s.choose(no, no, no) == s.AVERAGE


def test_wording_starts_at_fifteen_percent():
    assert s.wording(11.5, 10, s.SIMPLE) == "higher" and s.wording(11.49, 10, s.SIMPLE) == "same"
    assert s.wording(8.5, 10, s.ML) == "lower" and s.wording(8.51, 10, s.ML) == "same"
    assert s.wording(20, 10, s.AVERAGE) == "same" and s.wording(0, 0, s.ML) == "same"


def test_a_near_tie_goes_to_the_simplest():
    assert s.pick([1.0, 1.05, 1.1]) == 0
    assert s.pick([1.0, 1.05, 1.2]) == 2
    assert [v["k"] for v in s.SIMPLE_VERSIONS][::2] == [300, 100, 30, 10]
    assert s.ML_VERSIONS[0] == {"local": False, "trees": 100, "depth": 3, "tile": 2}


def test_saved_results_cannot_be_rewritten(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "OUT", tmp_path / "seasonal.json")
    monkeypatch.setattr(s, "REPORTS", tmp_path)
    s.put(final={"types": {}})
    with pytest.raises(RuntimeError, match="has been run"):
        s.final()
    (tmp_path / f"seasonal_forecast_from_{im.LAST}.csv").write_text("fixed")
    with pytest.raises(RuntimeError, match="already fixed"):
        s.save()


def test_the_published_verdicts_follow_from_the_published_scores():
    saved = json.loads(s.OUT.read_text())
    types = saved["final"]["types"]
    assert list(types) == s.TYPES
    for v in types.values():
        m = {k: np.array(x) for k, x in v["monthly"].items()}
        again = s.judge(m[s.AVERAGE], m[s.SIMPLE]), s.judge(m[s.AVERAGE], m[s.ML]), s.judge(m[s.SIMPLE], m[s.ML])
        assert [t["passed"] for t in again] == [v[k]["passed"] for k in ("simpleOverAverage", "mlOverAverage", "mlOverSimple")]
        assert s.choose(*again) == v["use"]
    rows = pd.read_csv(config.REPORTS / saved["saved"]["file"])
    assert len(rows) == len(s.LEADS) * len(config.AREAS) * len(s.TYPES) and not rows.duplicated(["month", "area", "type"]).any()
    assert (rows["use"] == rows["type"].map({t: v["use"] for t, v in types.items()})).all()
