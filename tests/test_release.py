import json
import subprocess

import numpy as np
import pandas as pd
import pytest
import shapely

from lantern import config, ranges, release, streets
from lantern.loader import cell_of
from lantern.ahead import correct
from lantern.improved import NAME, SIMPLE, judge, model
from lantern.improved_explain import SETS
from lantern.release import NEXT, TOP, nearest, ranks, reference, shaded, sites

RELEASE = config.WEB_DATA / "release.json"


@pytest.fixture(scope="module")
def data():
    return json.loads(RELEASE.read_text())


def saved_first(data):
    return pd.read_csv(config.REPORTS / f"improve_forecast_{data['version']['forecastMonth']}.csv")


def test_a_tie_across_the_line_is_left_out_whole():
    score = np.r_[[5.0, 4, 4, 4, 1], np.zeros(5)]
    assert shaded(score, 1).tolist() == [True] + [False] * 9
    assert shaded(score, 2).sum() == 1  # the three 4s straddle the line
    assert shaded(score, 4).sum() == 4
    assert shaded(score, 8).sum() == 5  # zeros never count


def test_equal_scores_share_a_rank():
    assert ranks([3, 5, 3, 1]).tolist() == [2, 1, 2, 4]


def test_squares_are_named_from_the_grid():
    assert [reference(c) for c in (0, 25, 26, 27, 28)] == ["A1", "Z1", "AA1", "AB1", "A2"]
    assert len({reference(c) for c in range(config.N_CELLS)}) == config.N_CELLS
    assert nearest(18 * config.NX + 14) == "Elvet"  # square O19


def test_sites_need_half_of_the_recent_incidents():
    lon, lat = config.LON0 + 1e-4, config.LAT0 - 1e-4
    row = lambda place, month="2026-10", kind="Burglary": {
        "Month": month, "Crime type": kind, "Longitude": str(lon), "Latitude": str(lat), "Location": f"On or near {place}"}
    months = [str(p) for p in pd.period_range("2025-01", "2026-10", freq="M")]
    found = lambda rows: sites(pd.DataFrame(rows), months)
    assert found([row("Prison"), row("High Street")]) == {0: ["a prison", .5]}
    assert found([row("Prison"), row("High Street"), row("High Street")]) == {}
    assert found([row("Prison", "2025-01"), row("High Street")]) == {}
    assert found([row("Prison", kind="Drugs"), row("High Street")]) == {}


def test_release_holds_no_forecast_for_police_led_or_sparse_types(data):
    for t in data["types"]:
        assert t["forecast"] == (t["name"] in data["forecasts"])
        if t["policeLed"]:
            assert not t["forecast"]
        else:
            assert t["forecast"] == (t["testIncidents"] >= 100)


def test_release_holds_only_places_and_counts(data):
    assert set(data) == {"source", "version", "grid", "squares", "months", "types", "counts", "forecasts", "places", "tests"}
    assert all(set(s) <= {"ref", "near", "site"} for s in data["squares"])
    assert all(len(c) == 3 for rows in data["counts"].values() for c in rows)


def test_every_listed_place_is_on_the_map(data):
    assert all(cell_of(*p["at"]) >= 0 for p in data["places"])
    assert "Browney" not in {p["name"] for p in data["places"]}  # just south of the squares


def test_areas_join_every_square_to_its_nearest_place(data):
    s = data["tests"]["learning"]["seasonal"]
    names = [a["name"] for a in s["areas"]]
    assert names == list(config.AREAS) and len(s["squares"]) == config.N_CELLS
    for square, area in zip(data["squares"], s["squares"]):
        assert square["near"] in config.AREAS[names[area]]
    assert all(s["squares"][a["centre"]] == i for i, a in enumerate(s["areas"]))


def test_the_seasonal_test_supports_what_the_site_says(data):
    """My area says no season was proven and shows the average. If this fails, rewrite its wording before changing the test."""
    types = data["tests"]["learning"]["seasonal"]["types"]
    assert len(types) == 11 and not {"Drugs", "Possession of weapons", "Other crime"} & set(types)
    assert {t for t, v in types.items() if v["use"] != "12-month average"} == {"Shoplifting", "Theft from the person"}
    assert all(v["use"] != "Simple seasonal" for v in types.values())


def test_shading_follows_the_average(data):
    for f in data["forecasts"].values():
        average, level = np.array(f["average"]), np.array(f["level"])
        assert all(len(v) == config.N_CELLS for k, v in f.items() if k != "later")
        assert (level == 2).sum() <= TOP and (level > 0).sum() <= NEXT
        assert average[level == 2].min() > average[level < 2].max()
        assert ranks(average).tolist() == f["averageRank"]


def test_average_is_the_last_twelve_months_of_counts(data):
    led = {t["name"] for t in data["types"] if t["policeLed"]}
    for name, f in data["forecasts"].items():
        total = np.zeros(config.N_CELLS)
        for t, rows in data["counts"].items():
            if t == name or (name == "all" and t not in led):
                for cell, month, k in rows:
                    total[cell] += k * (month >= len(data["months"]) - 12)
        assert np.allclose(total / 12, f["average"], atol=1e-4)


def test_the_explanation_matches_the_model(data):
    learned = data["tests"]["learning"]
    assert learned["firstMonth"] == config.HISTORY_FIRST and learned["months"] == 144 - 12
    assert learned["examples"] > learned["months"] * config.N_CELLS  # the map's squares, and others in the county
    assert learned["trees"] == model().max_iter
    assert [i["name"] for i in learned["inputs"]] == list(SETS)
    drops = {i["name"]: i["drop"] for i in learned["inputs"]}
    assert max(drops.values()) == drops["This square: past counts, both of the above"] > 0


def test_the_final_test_follows_from_its_months_and_is_still_a_tie(data):
    """The site's wording describes a tie. If this fails, rewrite the results page before changing the test."""
    f = data["tests"]["learning"]["final"]
    average, model_ = (np.array([m[k] for m in f["monthly"]]) for k in ("average", "model"))
    again = judge(model_, average)
    assert {k: again[k] for k in ("wins", "ties", "losses", "months", "needed", "result")} == {
        k: f["verdict"][k] for k in ("wins", "ties", "losses", "months", "needed", "result")}
    assert np.allclose([again[k] for k in ("gap", "low", "high")], [f["verdict"][k] for k in ("gap", "low", "high")], atol=1e-5)
    assert np.isclose(model_.mean(), f["share"][NAME], atol=1e-5) and np.isclose(average.mean(), f["share"]["12-month average"], atol=1e-5)
    assert f["verdict"]["result"] == f["fading"]["result"] == "tie" and SIMPLE in f["share"]
    assert data["version"]["recommended"] == "average"
    assert f["best"] > max(f["share"].values())


def test_the_growing_forecast_ends_at_the_finished_one(data):
    g = data["tests"]["learning"]["growing"]
    assert g["steps"][-1] == model().max_iter and len(g["forecast"]) == len(g["steps"])
    assert np.allclose(g["forecast"][-1], saved_first(data)["model"], atol=0.0051)  # before its counts are corrected
    ahead = data["tests"]["learning"]["ahead"]
    later = pd.read_csv(config.REPORTS / f"ahead_forecast_from_{data['version']['lastMonth']}.csv")
    assert ahead["steps"] == g["steps"] and list(ahead["growing"]) == list(data["forecasts"]["all"]["later"])
    for month, steps in ahead["growing"].items():
        assert np.allclose(steps[-1], later[f"model_{month}"], atol=0.0501)


def test_the_monthly_results_give_the_published_verdicts(data):
    for t in (data["tests"]["recent"], data["tests"]["older"]):
        gap = np.array([m["model"] - m["average"] for m in t["monthly"]]).round(6)
        assert [(gap > 0).sum(), (gap == 0).sum(), (gap < 0).sum()] == [t["verdict"][k] for k in ("wins", "ties", "losses")]
        assert np.isclose(np.mean([m["average"] for m in t["monthly"]]), t["share"]["12-month average"], atol=1e-5)
        assert t["from"] == t["monthly"][0]["month"] and t["to"] == t["monthly"][-1]["month"]
        assert t["best"] >= max(t["share"].values())


def test_ranges_hold_the_middle_of_what_followed():
    rng = np.random.default_rng(0)
    average = rng.uniform(1, 30, 40_000)
    bands = ranges.learn(average, rng.poisson(average))
    assert [b["from"] for b in bands] == ranges.BANDS
    fresh = rng.uniform(1, 30, 40_000)
    low, high = ranges.limits(fresh, bands)
    held = rng.poisson(fresh)
    assert .75 < ((held >= low) & (held <= high)).mean() < .9
    assert ranges.limits([.5, 0], bands)[1].tolist() == [-1, -1]  # too few to say
    assert ranges.learn(average[:50], average[:50]) == []


def test_a_count_on_the_edge_stays_in_the_range():
    average = np.full(200, 1.5)
    bands = ranges.learn(average, np.r_[np.zeros(60), np.full(80, 1.0), np.full(60, 3.0)])
    assert [v.tolist() for v in ranges.limits([1.5, 1.4167], bands)] == [[0, 0], [3, 2]]


def test_published_ranges_are_checked_on_later_months(data):
    r = data["tests"]["older"]["ranges"]
    assert r["to"] < r["check"]["from"] and r["check"]["to"] == data["months"][-1]
    assert r["check"]["held"] / r["check"]["forecasts"] >= r["share"]
    assert set(r["check"]["types"]) == set(r["types"])
    low, high = ranges.limits(data["forecasts"]["all"]["average"], r["types"]["all"])
    given = high >= 0
    assert given.any() and (low[given] <= high[given]).all()
    average = np.array(data["forecasts"]["all"]["average"])[given]
    assert ((low[given] <= average) & (average <= high[given] + 1)).all()


def test_release_matches_the_pipeline(data):
    source = config.PROCESSED / "monthly_counts.parquet"
    if not source.exists():
        pytest.skip("Run the pipeline first")
    d = pd.read_parquet(source)
    assert d.groupby("crime_type")["incidents"].sum().to_dict() == {
        t: sum(k for _, _, k in rows) for t, rows in data["counts"].items()}
    assert d.groupby("month")["incidents"].sum().tolist() == [
        sum(k for rows in data["counts"].values() for _, m, k in rows if m == i) for i in range(len(data["months"]))]
    saved = pd.read_parquet(config.PROCESSED / "forecast.parquet").sort_values("cell")
    assert np.allclose(saved["average_12_month"], data["forecasts"]["all"]["average"], atol=1e-4)


def test_the_map_shows_the_forecast_that_was_saved_first(data):
    saved = saved_first(data)
    points = json.loads((config.REPORTS / "ahead.json").read_text())["tests"][0]["correction"]
    assert np.allclose(correct(saved["model"], points), data["forecasts"]["all"]["model"], atol=3e-4)
    assert np.allclose(saved["average"], data["forecasts"]["all"]["average"], atol=1e-4)


def test_street_shapes_are_cut_to_the_map():
    box = (0, 0, 1, 1)
    cut = streets.clip(shapely.to_wkb(shapely.LineString([(-1, .5), (2, .5)])), box)
    assert cut["type"] == "LineString" and sorted(cut["coordinates"]) == [[0, .5], [1, .5]]
    assert streets.clip(shapely.to_wkb(shapely.LineString([(2, 2), (3, 3)])), box) is None


def test_only_openstreetmap_features_are_kept():
    row = lambda source, cls="residential": ("segment", {
        "id": source + cls, "subtype": "road", "class": cls, "names": {"primary": "A"}, "sources": [{"dataset": source}],
        "geometry": shapely.to_wkb(shapely.LineString([(streets.WEST, streets.SOUTH), (streets.EAST, streets.NORTH)]))})
    kept = streets.features([row("OpenStreetMap"), row("TomTom"), row("OpenStreetMap", "unknown")])
    assert [f["properties"] for f in kept] == [{"k": "minor", "n": "A"}]


def test_street_file_says_where_it_came_from():
    d = json.loads((config.WEB_DATA / "streets.json").read_text())
    assert d["source"]["release"] == streets.RELEASE and "ODbL" in d["source"]["licence"]
    assert {f["properties"]["k"] for f in d["features"]} >= {"major", "middle", "minor", "path", "water", "green", "rail"}


def test_a_shallow_copy_does_not_name_the_wrong_commit(monkeypatch, tmp_path):
    git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True)
    git("clone", "--depth", "1", config.ROOT.as_uri(), str(tmp_path / "copy"))
    monkeypatch.setattr(release, "ROOT", tmp_path / "copy")
    assert release.model_commit() is None
