"""Monthly area forecasts must use nothing published later, cover every square once and follow the rule fixed beforehand."""
import json

import numpy as np
import pandas as pd
import pytest

from lantern import config, improved as im, seasonal as s
from lantern.release import area_of_squares


def small(months=40, places=30):
    """Invented counts: busier in winter for the first type only."""
    winter = 1 + np.cos(2 * np.pi * (np.arange(months) - 2) / 12)[:, None] * .8
    counts = np.random.default_rng(1).poisson(4, (months, places, len(s.TYPES))).astype(float)
    counts[:, :, 0] = np.random.default_rng(2).poisson(6 * winter, (months, places))
    return counts


@pytest.mark.parametrize("lead", s.LEADS)
def test_nothing_after_the_last_published_month_is_used(lead):
    t, a, b = 36, small(), small()
    b[t - lead + 1:] = 99  # not yet published when the forecast is made
    for v in s.SIMPLE_VERSIONS:
        assert (s.simple(a, t, lead, v) == s.simple(b, t, lead, v)).all()
    assert all((x == y).all() for x, y in zip(s.inputs(a, t, lead), s.inputs(b, t, lead)))
    one, two = (s.machine(c, [(lead, t)], 5, 2, jobs=1)[lead, t] for c in (a, b))
    assert (one == two).all()


def test_the_last_published_month_is_used():
    a, b = small(), small()
    b[34] = 99
    assert (s.average(a, 36, 2) != s.average(b, 36, 2)).any()


def test_past_seasons_are_the_same_month_of_earlier_years():
    counts = np.zeros((40, 12, len(s.TYPES)))
    counts[[12, 24]] = 5  # the month index 36 falls in, one and two years before
    happened, expected = s.past(counts, 36, 2)
    assert (happened == 5).all()  # index 12 has no 12-month average two months before it, so it cannot count
    assert np.allclose(expected, 5 / 12)


def test_months_are_named_correctly():
    X, _ = s.inputs(small(), 26, 2)  # index 0 is November 2014, so 26 is January 2017
    assert config.HISTORY_FIRST == "2014-11" and (X[:, :, s.INPUTS.index("Month")] == 0).all()
    assert np.allclose(X[:, :, s.INPUTS.index("Winter to summer")], 1)


def test_methods_find_a_season_that_is_there():
    counts = small(64, 60)
    tests = range(52, 64)
    wanted = [(h, t) for t in tests for h in s.LEADS]
    total = lambda f: s.scores(f, counts, tests)[0].mean()
    plain = total({(h, t): s.average(counts, t, h)[:10] for h, t in wanted})
    assert total({(h, t): s.simple(counts, t, h, ("county", 30)) for h, t in wanted}) < plain
    assert total(s.machine(counts, wanted, 60, 3)) < plain


def test_every_square_is_in_one_area_and_no_count_is_lost():
    area = area_of_squares()
    assert len(area) == config.N_CELLS and set(area) == set(range(len(config.AREAS)))
    cube = np.zeros((2, im.WIDE * im.HIGH, len(im.TYPES)), np.float32)
    cube[0, im.map_squares()] = 1
    cube[1, [0, 50_000, im.WIDE * im.HIGH - 1]] = 2
    for side in (8, 4):
        counts = s.places(cube, side)
        assert (counts[0, :len(config.AREAS), 0] == np.bincount(area)).all() and not counts[0, len(config.AREAS):].any()
        assert (counts[1].sum(axis=0) == 6).all()


def test_a_place_in_no_area_is_refused(monkeypatch):
    monkeypatch.setitem(config.PLACES, "Nowhere", (-1.57, 54.77))
    with pytest.raises(ValueError):
        area_of_squares()


@pytest.mark.parametrize("name", config.POLICE_LED)
def test_police_led_types_are_refused(name):
    assert name not in s.TYPES and "Other crime" not in s.TYPES and len(s.TYPES) == 11
    with pytest.raises(ValueError):
        s.places(np.zeros((1, 1, 1)), 8, [name])


def test_the_rule_needs_both_parts():
    zero = np.zeros(48)
    assert s.judge(zero, zero + .01)["better"]  # a positive gap is a lower deviance for ours
    assert not s.judge(zero + .01, zero)["better"]
    assert not s.judge(zero, zero)["better"]
    assert not s.judge(zero, np.r_[np.full(24, .02), zero[:24]])["better"]  # 24 wins of 48 is not enough
    assert not s.judge(zero, np.r_[np.full(36, .01), np.full(12, -.05)])["better"]  # most months, but not clear of chance


def test_the_interval_is_widened_for_eleven_types():
    assert np.isclose(s.LEVEL, 100 - 5 / 11)
    gap = np.random.default_rng(0).normal(.01, .03, 48)
    wide, usual = s.judge(-gap, 0 * gap), s.judge(-gap, 0 * gap, 95)
    assert wide["low"] < usual["low"] and wide["high"] > usual["high"]


def test_machine_learning_must_beat_both():
    yes, no = {"better": True}, {"better": False}
    assert s.choose(yes, yes, yes) == s.choose(no, yes, yes) == s.ML
    assert s.choose(yes, yes, no) == s.choose(yes, no, yes) == s.SIMPLE
    assert s.choose(no, yes, no) == s.choose(no, no, yes) == s.AVERAGE


def test_wording_starts_at_fifteen_per_cent():
    assert s.wording(11.5, 10, s.SIMPLE) == "higher" and s.wording(8.5, 10, s.ML) == "lower"
    assert s.wording(11.49, 10, s.SIMPLE) == s.wording(8.51, 10, s.SIMPLE) == "same"
    assert s.wording(20, 10, s.AVERAGE) == s.wording(0, 0, s.ML) == "same"


def test_a_simpler_version_is_kept_when_scores_are_close():
    assert s.pick(["simple", "other"], [1.0009, 1]) == "simple"
    assert s.pick(["simple", "other"], [1.0011, 1]) == "other"


def test_the_final_test_runs_once_and_needs_committed_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "OUT", tmp_path / "seasonal.json")
    monkeypatch.setattr(s, "CHOSEN", (("county", 30), (8, 60, 3)))
    with pytest.raises(RuntimeError, match="CHOSEN"):
        s.final()
    s._write({"search": {"chosen": [["county", 30], [8, 60, 3]]}, "final": {}})
    with pytest.raises(RuntimeError, match="has been run"):
        s.final()


def test_a_saved_forecast_cannot_be_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "OUT", tmp_path / "seasonal.json")
    monkeypatch.setattr(s, "REPORTS", tmp_path)
    monkeypatch.setattr(s, "CHOSEN", (("county", 30), (8, 60, 3)))
    s._write({"search": {"chosen": [["county", 30], [8, 60, 3]]}, "final": {}})
    (tmp_path / f"seasonal_forecast_from_{im.LAST}.csv").write_text("saved")
    with pytest.raises(RuntimeError, match="already fixed"):
        s.save()


def test_the_published_verdicts_follow_from_the_monthly_scores():
    final = json.loads((config.REPORTS / "seasonal.json").read_text())["final"]
    report = (config.REPORTS / "seasonal_results.md").read_text(encoding="utf-8")
    assert [t["type"] for t in final["types"]] == s.TYPES
    for t in final["types"]:
        a, b, c = (t["monthly"][m] for m in (s.AVERAGE, s.SIMPLE, s.ML))
        again = s.judge(b, a), s.judge(c, a), s.judge(c, b)
        assert [v["better"] for v in again] == [t[k]["better"] for k in ("simpleAverage", "mlAverage", "mlSimple")]
        assert s.choose(*again) == t["method"]
        assert any(r.startswith(f"| {t['type']} |") and r.endswith(f"| {t['method']} |") for r in report.splitlines())


def test_the_saved_forecast_uses_the_method_that_won():
    final = json.loads((config.REPORTS / "seasonal.json").read_text())["final"]
    saved = pd.read_csv(config.REPORTS / f"seasonal_forecast_from_{im.LAST}.csv")
    assert len(saved) == len(s.LEADS) * len(config.AREAS) * len(s.TYPES)
    method = {t["type"]: t["method"] for t in final["types"]}
    assert (saved["method"] == saved["type"].map(method)).all()
    assert saved.loc[saved["wording"] != "same", "type"].unique().tolist() == ["Theft from the person"]


def test_the_site_has_every_area_and_the_published_verdicts():
    shown = json.loads((config.WEB_DATA / "release.json").read_text(encoding="utf-8"))["tests"]["learning"]["seasonal"]
    final = json.loads((config.REPORTS / "seasonal.json").read_text())["final"]
    assert shown["areas"] == list(config.AREAS) and shown["area"] == area_of_squares().tolist()
    assert [(t["name"], t["method"]) for t in shown["types"]] == [(t["type"], t["method"]) for t in final["types"]]
    # The page says one type passed, and shows no forecast. If this changes, rewrite the page first.
    assert [t["name"] for t in shown["types"] if t["method"] != s.AVERAGE] == ["Theft from the person"]
