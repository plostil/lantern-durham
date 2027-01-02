"""The saved forecasts are scored once each, by the published measure, and only if nothing about them has changed."""
import json
import shutil

import numpy as np
import pytest

from lantern import config, improved as im, live
from lantern.ranges import limits

DATA = json.loads((config.WEB_DATA / "release.json").read_text(encoding="utf-8"))
HEADER = "Crime ID,Month,Longitude,Latitude,LSOA code,Crime type\n"


def counts():
    """Months x squares, from the totals the site shows."""
    out = np.zeros((len(DATA["months"]), config.N_CELLS))
    for t, rows in DATA["counts"].items():
        if t not in config.POLICE_LED:
            for c, m, k in rows:
                out[m, c] += k
    return out


def police_csv(actual, month, extra=""):
    """A police file with one incident on the centre of a square for each one counted."""
    rows = []
    for c in np.flatnonzero(actual):
        lon = config.LON0 + (c % config.NX + .5) * config.SIDE / config.KX
        lat = config.LAT0 - (c // config.NX + .5) * config.SIDE / config.KY
        rows += [f",{month},{lon:.6f},{lat:.6f},,Anti-social behaviour\n"] * int(actual[c])
    return (HEADER + "".join(rows) + extra).encode()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """A copy of the reports, with a police site that has published November to order."""
    for name in live.FIXED:
        shutil.copy(config.REPORTS / name, tmp_path)
    monkeypatch.setattr(live, "REPORTS", tmp_path)
    monkeypatch.setattr(live, "LIVE", tmp_path / "live")
    monkeypatch.setattr(live, "published_months", lambda: {"2026-10", "2026-11"})
    monkeypatch.setattr(live, "fetch", lambda *_: None)

    def publish(actual, extra=""):
        (tmp_path / "live").mkdir(exist_ok=True)
        (tmp_path / "live" / "2026-11-durham-street.csv").write_bytes(police_csv(actual, "2026-11", extra))
        monkeypatch.setattr(live, "police_file", lambda m: live.raw_files(tmp_path / "live").get(m))
    return tmp_path, publish


def test_the_saved_files_have_not_changed():
    forecasts, tests = live.saved()
    assert list(tests) == ["2026-11", "2026-12", "2027-01", "2027-02", "2027-03", "2027-04"]
    assert len(forecasts) == config.N_CELLS


def test_a_changed_forecast_is_refused(desk):
    path = desk[0] / live.FORECASTS
    path.write_text(path.read_text().replace("0.0053", "0.0054", 1))
    with pytest.raises(RuntimeError, match="not the file that was saved"):
        live.live()


@pytest.mark.parametrize("lead", [1, 6])
def test_the_measure_is_the_published_one(lead):
    """October 2026 scored here must give the share already published for the average."""
    c, test = counts(), json.loads((config.REPORTS / "ahead.json").read_text())["tests"][lead - 1]
    t = len(c) - 1
    got = live.score(c[t], c[t - lead - 11:t - lead + 1].mean(axis=0), np.arange(1., config.N_CELLS + 1), test)
    assert got["average"] == pytest.approx(test["monthly"]["average"][-1], abs=2e-6)


def test_ranges_are_checked_only_where_one_was_given():
    forecasts, tests = live.saved()
    average = forecasts["average"].to_numpy()
    test = tests["2026-11"]
    low, high = limits(average, test["ranges"]["bands"])
    got = live.score(np.maximum(low, np.round(average)), average, average, test)["ranges"]
    assert got["forecasts"] == (high >= 0).sum() == got["held"]


def test_a_month_is_scored_once(desk):
    folder, publish = desk
    actual = counts()[-1]
    drugs = f",2026-11,{config.LON0 + .001},{config.LAT0 - .001},,Drugs\n"
    publish(actual, drugs * 5)
    live.live()
    first = (folder / "live_scores.json").read_text()
    (one,) = json.loads(first)
    assert (one["month"], one["lead"], one["recorded"]) == ("2026-11", 1, actual.sum())  # drugs left out
    text = (folder / "live_results.md").read_text()
    assert "1 of 6 months scored" in text and "Still to come: December 2026" in text
    publish(actual * 2)  # a later correction by the police
    live.live()
    assert (folder / "live_scores.json").read_text() == first


def test_an_incomplete_file_waits_and_can_be_scored_later(desk):
    folder, publish = desk
    actual = counts()[-1]
    publish(np.floor(actual / 4))
    live.live()
    assert json.loads((folder / "live_scores.json").read_text()) == []
    publish(actual)
    live.live()
    assert len(json.loads((folder / "live_scores.json").read_text())) == 1


def test_nothing_is_scored_before_it_is_published(desk):
    live.live()  # the site lists November, but has no file from Durham
    assert json.loads((desk[0] / "live_scores.json").read_text()) == []
    assert "No month has been scored yet" in (desk[0] / "live_results.md").read_text()


def test_the_published_scores_match_their_report():
    scores = json.loads((config.REPORTS / "live_scores.json").read_text())
    assert (config.REPORTS / "live_results.md").read_text(encoding="utf-8") == live.render(scores, list(live.saved()[1]))
