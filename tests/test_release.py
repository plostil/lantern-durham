import json
import subprocess

import numpy as np
import pandas as pd
import pytest
import shapely

from lantern import config, release, streets
from lantern.loader import cell_of
from lantern.model import FEATURES, LOOKBACK, boosted_trees
from lantern.release import NEXT, TOP, nearest, ranks, reference, shaded, sites

RELEASE = config.WEB_DATA / "release.json"


@pytest.fixture(scope="module")
def data():
    return json.loads(RELEASE.read_text())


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


def test_shading_follows_the_average(data):
    for f in data["forecasts"].values():
        average, level = np.array(f["average"]), np.array(f["level"])
        assert all(len(v) == config.N_CELLS for v in f.values())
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
    assert learned["months"] == len(data["months"]) - LOOKBACK
    assert learned["examples"] == learned["months"] * config.N_CELLS
    assert learned["trees"] == boosted_trees().max_iter
    assert sorted(i["name"] for i in learned["inputs"]) == sorted(FEATURES)
    drops = [i["drop"] for i in learned["inputs"]]
    assert drops == sorted(drops, reverse=True) and drops[0] > 0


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
    assert np.allclose(saved["model"], data["forecasts"]["all"]["model"], atol=1e-4)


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
