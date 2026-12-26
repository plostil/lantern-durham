import re
import shutil
import zipfile

import numpy as np
import pytest

from lantern import cli, config, report
from lantern.compare import compare, matches, prototype_counts
from lantern.download import absent_months, latest_months
from lantern.loader import cell_of, clean, month_range, monthly_counts, raw_files, read_raw

HEAD = ("Crime ID,Month,Reported by,Falls within,Longitude,Latitude,Location,LSOA code,LSOA name,"
        "Crime type,Last outcome category,Context")


def row(id="", month="2024-01", lon="-1.5757", lat="54.777", type="Burglary", outcome="", where="On or near A"):
    return f'{id},{month},D,D,{lon},{lat},"{where}",E01,County Durham 001A,{type},{outcome},'


def write(folder, month, rows, mark=""):
    (folder / f"{month}-durham-street.csv").write_text(mark + "\n".join([HEAD, *rows]) + "\n", encoding="utf-8")


def load(folder):
    files = raw_files(folder)
    return files, read_raw(files)


def test_grid_settings_match_the_prototype():
    html = config.PROTOTYPE.read_text(encoding="utf-8")
    found = re.search(r"NX=(\d+),NY=(\d+),N=NX\*NY,S=(\d+),L0=(-[\d.]+),T0=([\d.]+),KX=(\d+),KY=(\d+)", html)
    assert [float(v) for v in found.groups()] == [
        config.NX, config.NY, config.SIDE, config.LON0, config.LAT0, config.KX, config.KY]
    assert "PRO=['Drugs','Possession of weapons']" in html


def test_cells_at_corners_and_outside():
    e = 1e-6
    right = config.LON0 + config.NX * config.SIDE / config.KX
    low = config.LAT0 - config.NY * config.SIDE / config.KY
    lon = [config.LON0 + e, right - e, config.LON0 - e, right + e, -1.57, -1.57, np.nan]
    lat = [config.LAT0 - e, low + e, 54.78, 54.78, config.LAT0 + e, low - e, 54.78]
    assert cell_of(lon, lat).tolist() == [0, config.N_CELLS - 1, -1, -1, -1, -1, -1]


def test_every_row_gets_one_outcome(tmp_path):
    write(tmp_path, "2024-01", [
        row("a"), row("a"),                       # identical with an ID: one removed
        row("b", outcome="x"), row("b", outcome="y"),  # shared ID, different details: both kept
        row(type="Anti-social behaviour"), row(type="Anti-social behaviour"),  # no ID: both kept
        row("c", lon="", lat=""), row("d", lon="0", lat="0"), row("e", month="2024-13"), row("f", type=""),
        row("g", type="Drugs"), row("h", where="On or near A, B"),
    ], mark="\ufeff")
    _, raw = load(tmp_path)
    out, status = clean(raw)
    assert status.value_counts().to_dict() == {
        "kept": 7, "identical row with the same crime ID": 1, "missing location": 1,
        "outside the map": 1, "bad month": 1, "missing crime type": 1}
    assert len(out) == 7
    assert out.loc[~out["in_default_forecast"], "crime_type"].tolist() == ["Drugs"]
    assert len(clean(raw, remove_duplicates=False)[0]) == 8


def test_clean_data_carries_no_identifiers(tmp_path):
    write(tmp_path, "2024-01", [row("a", outcome="x")])
    out, _ = clean(load(tmp_path)[1])
    assert list(out.columns) == ["month", "longitude", "latitude", "cell", "crime_type", "lsoa_code",
                                 "in_default_forecast"]


def test_zip_and_csv_overlap(tmp_path):
    write(tmp_path, "2024-01", [row("a")])
    body = (tmp_path / "2024-01-durham-street.csv").read_bytes()
    with zipfile.ZipFile(tmp_path / "x.zip", "w") as z:
        z.writestr("2024-01/2024-01-durham-street.csv", body)
        z.writestr("2024-01/2024-01-cleveland-street.csv", body)
    assert list(raw_files(tmp_path)) == ["2024-01"]
    write(tmp_path, "2024-01", [row("b")])
    with pytest.raises(ValueError, match="appears twice"):
        raw_files(tmp_path)


def test_missing_column_and_empty_folder(tmp_path):
    with pytest.raises(FileNotFoundError):
        raw_files(tmp_path)
    (tmp_path / "2024-01-durham-street.csv").write_text("Month,Longitude\n2024-01,1\n")
    with pytest.raises(ValueError, match="lacks columns"):
        load(tmp_path)


def test_missing_month_is_not_counted_as_zero(tmp_path):
    write(tmp_path, "2024-01", [row("a"), row("b")])
    write(tmp_path, "2024-03", [row("c", month="2024-03")])
    files, raw = load(tmp_path)
    out, status = clean(raw)
    counts = monthly_counts(out, list(files))
    assert set(counts["month"]) == {"2024-01", "2024-03"}
    assert len(counts) == config.N_CELLS * 2 * len(config.CRIME_TYPES)
    assert counts["incidents"].sum() == 3
    with pytest.raises(ValueError, match="not listed"):
        monthly_counts(out, ["2024-01"])
    q = report.quality(raw, out, status, files)
    text = report.render(q, {})
    assert q["by_type"].sum(axis=1).to_dict() == {"2024-01": 2, "2024-03": 1}
    assert "**Missing months.** February 2024" in text
    assert "2 of 36. **Incomplete**" in text and "**Not run.**" in text


def test_shared_ids_exclude_exact_repeats(tmp_path):
    far = dict(lon="-1.9", lat="54.6")
    write(tmp_path, "2024-01", [row("a"), row("a"), row("b", outcome="x"), row("b", outcome="y"),
                                row("c", **far), row("c", **far)])
    files, raw = load(tmp_path)
    q = report.quality(raw, *clean(raw), files)
    assert (q["shared_ids"], q["shared_ids_map"], q["id_repeats"]) == (1, 1, 2)
    assert q["status"]["identical row with the same crime ID"] == 1


def test_rows_from_another_month_stop_the_run(tmp_path):
    write(tmp_path, "2024-01", [row("a", month="2024-02")])
    with pytest.raises(ValueError, match="another month"):
        load(tmp_path)


def test_mac_metadata_files_are_ignored(tmp_path):
    write(tmp_path, "2024-01", [row("a")])
    (tmp_path / "__MACOSX").mkdir()
    (tmp_path / "__MACOSX" / "._2024-01-durham-street.csv").write_bytes(b"junk")
    assert list(raw_files(tmp_path)) == ["2024-01"]


def test_short_download_is_noticed(tmp_path):
    with zipfile.ZipFile(tmp_path / "x.zip", "w") as z:
        z.writestr("2024-01/2024-01-durham-street.csv", HEAD)
    assert absent_months(tmp_path / "x.zip", "2024-01", "2024-02") == ["2024-02"]


def test_hand_added_files_do_not_borrow_the_download_date():
    source = {"file": "a.zip", "source": "site", "downloaded": "2026-01-01"}
    assert cli.origin("a.zip!2024-01/x.csv", source)["downloaded"] == "2026-01-01"
    assert cli.origin("x.csv", source) == {"source": "added by hand"}


def test_latest_months():
    dates = [{"date": d} for d in reversed(month_range("2020-01", "2024-12"))]
    assert latest_months(dates) == ("2022-01", "2024-12")
    with pytest.raises(RuntimeError):
        latest_months(dates[:10])


@pytest.fixture(scope="module")
def browser_run(tmp_path_factory):
    """Invented rows that stress the edges of the grid, quoting and duplicates, over 38 months."""
    if not shutil.which("node"):
        pytest.skip("Node.js not installed")
    folder, rng = tmp_path_factory.mktemp("raw"), np.random.default_rng(1)
    for m in month_range("2021-01", "2024-02"):
        rows = [row(str(i), m, f"{rng.uniform(-1.64, -1.50):.6f}", f"{rng.uniform(54.74, 54.82):.6f}",
                    str(rng.choice(config.CRIME_TYPES))) for i in range(60)]
        rows += [row("dup", m), row("dup", m), row("q", m, where="On or near A, B"), row("z", m, "", "")]
        write(folder, m, rows)
    files, raw = load(folder)
    return raw, prototype_counts(files)


def test_loader_matches_the_real_prototype(browser_run):
    raw, theirs = browser_run
    table, months = compare(clean(raw, remove_duplicates=False)[0], theirs)
    assert months == month_range("2021-03", "2024-02")
    assert matches(table), table.to_string()


def test_comparison_notices_one_moved_and_one_missing_incident(browser_run):
    raw, theirs = browser_run
    mine, _ = clean(raw, remove_duplicates=False)
    moved = mine.copy()
    moved.loc[moved.index[-1], "cell"] = (moved["cell"].iloc[-1] + 1) % config.N_CELLS
    table, _ = compare(moved, theirs)
    assert not matches(table) and table["months_different"].eq(0).all()
    assert not matches(compare(mine.iloc[:-1], theirs)[0])


def test_comparison_rejects_a_prototype_that_loses_a_month(browser_run):
    raw, theirs = browser_run
    totals = dict(list(theirs["all"]["totals"].items())[:-1])
    broken = {**theirs, "all": {**theirs["all"], "totals": totals}}
    with pytest.raises(RuntimeError, match="expected months"):
        compare(clean(raw, remove_duplicates=False)[0], broken)


def test_verdict_admits_older_months_were_not_compared(browser_run, tmp_path):
    raw, theirs = browser_run
    out, status = clean(raw)
    files = dict.fromkeys(sorted(raw["file_month"].unique()))
    result, months = compare(clean(raw, remove_duplicates=False)[0], theirs)
    text = report.render(report.quality(raw, out, status, files), {}, result, months)
    assert "in the latest 36 months. 2 older months were not compared." in text
