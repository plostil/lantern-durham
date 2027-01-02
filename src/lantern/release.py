"""Write the one file of figures that the app shows. The app itself never trains a model."""
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
import sklearn

from .config import (AREAS, KX, KY, LAT0, LON0, N_CELLS, NX, NY, PLACES, POLICE_LED, PROCESSED, REPORTS, ROOT, SIDE, WEB_DATA)
from . import improved
from .ahead import LEADS, correct, type_forecast
from .evaluate import by_type, slots
from .loader import cell_of, raw_files, read_raw
from .model import BENCHMARK, MAIN, forecast
from .phase2 import load

TOP, NEXT = slots(N_CELLS), round(N_CELLS * .15)


def reference(cell):
    """Grid reference: column letter then row number, such as L14."""
    x, y = cell % NX, cell // NX
    return ("" if x < 26 else "A") + chr(65 + x % 26) + str(y + 1)


def nearest(cell):
    x, y = (cell % NX + .5) * SIDE, (cell // NX + .5) * SIDE
    return min(PLACES, key=lambda p: np.hypot((PLACES[p][0] - LON0) * KX - x, (LAT0 - PLACES[p][1]) * KY - y))


def area_of_squares():
    """Number of the area each square belongs to, in the order of AREAS. Every place must be in exactly one area."""
    if sorted(p for places in AREAS.values() for p in places) != sorted(PLACES):
        raise ValueError("Every place must be in exactly one area.")
    area = {p: i for i, places in enumerate(AREAS.values()) for p in places}
    return np.array([area[nearest(c)] for c in range(N_CELLS)])


def shaded(score, places):
    """Squares in the first `places` ranks. Zeros never count, and a tie that crosses the line is left out whole."""
    s = np.asarray(score, float).round(9)
    order = np.sort(s)[::-1]
    line = order[places - 1]
    return (s > 0) & ((s > line) if order[places] == line else (s >= line))


def ranks(score):
    """Rank 1 is highest. Equal scores share a rank."""
    s = np.asarray(score, float).round(9)
    return (s[None, :] > s[:, None]).sum(axis=1) + 1


# Police map points that name a closed or staffed site, where street-safety advice may not fit.
SITES = {"Prison": "a prison", "Hospital": "a hospital", "Police Station": "a police station"}


def sites(rows, months):
    """Squares where at least half of the last 12 months' incidents sit on a map point for one such site."""
    d = rows[rows["Month"].isin(months[-12:]) & ~rows["Crime type"].isin(POLICE_LED)]
    lon, lat = (pd.to_numeric(d[c], errors="coerce") for c in ("Longitude", "Latitude"))
    d = d[lon.notna() & lat.notna()]
    d = d.assign(cell=cell_of(lon.dropna().to_numpy(), lat.dropna().to_numpy()),
                 site=d["Location"].str.removeprefix("On or near ").map(SITES))
    d = d[d["cell"] >= 0]
    share = d.groupby(["cell", "site"]).size() / d.groupby("cell").size()
    return {int(c): [site, round(float(v), 2)] for (c, site), v in share.items() if v >= .5}


def first_model(counts, months, upcoming):
    return (forecast(m, counts, [*months, upcoming], len(months)) for m in (BENCHMARK, MAIN))


def forecast_entry(average, model):
    care = shaded(average, TOP)
    return {
        "average": [round(float(v), 4) for v in average], "model": [round(float(v), 4) for v in model],
        "averageRank": ranks(average).tolist(), "modelRank": ranks(model).tolist(),
        "level": np.where(care, 2, np.where(shaded(average, NEXT), 1, 0)).tolist(),
    }


def monthly(name):
    """Share of incidents caught in each test month, and the most that 41 squares could have caught."""
    s = pd.read_csv(REPORTS / name)
    w = s.pivot(index="month", columns="method", values="caught_share")
    best = s[s["method"].eq(BENCHMARK)].set_index("month")["best_possible_share"]
    return {"monthly": [{"month": m, "average": round(float(w.at[m, BENCHMARK]), 6), "model": round(float(w.at[m, MAIN]), 6)} for m in w.index],
            "best": round(float(best.mean()), 6)}


def improved_forecast(average, upcoming):
    """The improved model's forecast, as saved and dated by git before the police published the month."""
    saved = pd.read_csv(REPORTS / f"improve_forecast_{upcoming}.csv")
    if not np.allclose(saved["average"], average, atol=1e-4):
        raise RuntimeError("The saved forecast was made from other police files.")
    return saved["model"].to_numpy()


def later_forecasts(average, last):
    """The improved model for each month from one to six ahead, with its counts corrected. The order of the squares is as saved."""
    saved = pd.read_csv(REPORTS / f"ahead_forecast_from_{last}.csv")
    if not np.allclose(saved["average"], average, atol=1e-4):
        raise RuntimeError("The saved later forecasts were made from other police files.")
    tests = json.loads((REPORTS / "ahead.json").read_text())["tests"]
    raw = {t["month"]: saved[f"model_{t['month']}"].to_numpy() for t in tests}
    return raw, {t["month"]: correct(raw[t["month"]], t["correction"]) for t in tests}


def ahead_tests():
    """How well each distance did, and what the site needs to explain the later forecasts."""
    r, site = (json.loads((REPORTS / f).read_text()) for f in ("ahead.json", "ahead_site.json"))
    return {"from": r["from"], "to": r["to"],
            "tests": [{k: t[k] for k in ("lead", "month", "average", "model", "verdict", "counts")} for t in r["tests"]],
            "types": r["types"], "steps": site["steps"], "growing": site["growing"], "falseAlarms": site["falseAlarms"],
            "ranges": site["ranges"]}


def final_test():
    """The improved model's one final test, with every earlier method over the same months."""
    r = json.loads((REPORTS / "improve_final.json").read_text())
    s = pd.concat([pd.read_csv(REPORTS / f) for f in ("history_backtest.csv", "backtest.csv")])
    s = s[s["month"].between(r["from"], r["to"])]
    average, model = (r["monthly"][n] for n in (BENCHMARK, improved.NAME))
    rows = s[s["method"].eq(BENCHMARK)].sort_values("month")
    if len(rows) != len(average) or not np.allclose(rows["caught_share"], average, atol=1e-5):
        raise RuntimeError("The final test and the earlier tests disagree about the 12-month average.")
    others = {m: round(float(v), 6) for m, v in s.groupby("method")["caught_share"].mean().items()}
    return {"from": r["from"], "to": r["to"], "verdict": r["against"][BENCHMARK], "fading": r["against"][improved.SIMPLE],
            "share": dict(sorted({**others, **r["share"]}.items(), key=lambda v: -v[1])),
            "best": round(float(rows["best_possible_share"].mean()), 6),
            "monthly": [{"month": m, "average": a, "model": b} for m, a, b in zip(rows["month"], average, model)]}


def seasonal_test():
    """The areas, and what the test of monthly forecasts for them found. No forecast is passed on, because almost none passed."""
    final = json.loads((REPORTS / "seasonal.json").read_text())["final"]
    return {"areas": list(AREAS), "area": area_of_squares().tolist(), "from": final["from"], "to": final["to"],
            "types": [{"name": t["type"], "method": t["method"], "recorded": t["recorded"]} for t in final["types"]]}


def model_commit():
    """The commit that last changed the model code, or None if git cannot tell or changes are not yet committed."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()
    try:
        if git("rev-parse", "--is-shallow-repository") == "true":
            return None  # the history is cut short, so git would name the wrong commit
        path = "src/lantern/improved.py"
        return None if git("status", "--porcelain", "--", path) else git("log", "-1", "--format=%H", "--", path)[:12] or None
    except (OSError, subprocess.CalledProcessError):
        return None


def data_checksum():
    """One SHA-256 over the checksums of the police files, in month order."""
    files = [f for name in ("history_manifest.json", "raw_manifest.json") for f in json.loads((REPORTS / name).read_text())]
    return hashlib.sha256("\n".join(f["sha256"] for f in files).encode()).hexdigest()


def build():
    months, counts, cube = load()
    full = pd.read_parquet(PROCESSED / "monthly_counts.parquet")
    upcoming = str(pd.Period(months[-1]) + 1)
    tests = by_type(cube, months, sorted(cube)).set_index("type")
    enough = [t for t in tests.index if tests.loc[t, "enough"]]
    types = sorted(full["crime_type"].unique(),
                   key=lambda t: -int(full.loc[full["crime_type"].eq(t), "incidents"].sum()))
    month_index = {m: i for i, m in enumerate(months)}
    some = full[full["incidents"] > 0]
    phase2, history, ranges = (json.loads((REPORTS / f).read_text()) for f in ("phase2_summary.json", "history_summary.json", "ranges.json"))
    saved = pd.read_parquet(PROCESSED / "forecast.parquet")
    average, first = first_model(counts, months, upcoming)
    if not np.allclose(saved["average_12_month"], average, atol=1e-4) or not np.allclose(saved["model"], first, atol=1e-4):
        raise RuntimeError("The saved forecast is out of date. Run `python -m lantern phase2` first.")
    final = final_test()
    raw, ours = later_forecasts(average, months[-1])
    if not np.allclose(raw[upcoming], improved_forecast(average, upcoming), atol=2e-4):
        raise RuntimeError("One month ahead differs from the forecast saved first.")
    later = [m for m in ours if m != upcoming]
    longer = [*months, *ours]
    rounded = lambda v: [round(float(x), 3) for x in v]
    single = lambda t: {m: rounded(type_forecast(cube[t], longer, len(months), h)) for m, h in zip(later, LEADS[1:])}
    site = sites(read_raw(raw_files()), months)
    return {
        "source": {
            "figures": "Contains public sector information licensed under the Open Government Licence v3.0: "
                       "data.police.uk and the English Indices of Deprivation 2025",
            "places": "© OpenStreetMap contributors, Open Database License (ODbL) 1.0",
        },
        "version": {"forecastMonth": upcoming, "firstMonth": months[0], "lastMonth": months[-1],
                    "recommended": "model" if final["verdict"]["result"] == final["fading"]["result"] == "better" else "average",
                    "method": f"Gradient-boosted trees with a Poisson loss, trained on the whole county, scikit-learn {sklearn.__version__}",
                    "code": model_commit(), "data": data_checksum()},
        "grid": {"columns": NX, "rows": NY, "west": LON0, "north": LAT0, "width": SIDE / KX, "height": SIDE / KY},
        "squares": [{"ref": reference(c), "near": nearest(c), **({"site": site[c]} if c in site else {})} for c in range(N_CELLS)],
        "months": months,
        "types": [{"name": t, "policeLed": t in POLICE_LED, "forecast": t in enough,
                   "testIncidents": None if t in POLICE_LED else int(tests.loc[t, "incidents"])} for t in types],
        "counts": {t: [[int(c), month_index[m], int(k)] for c, m, k in
                       g.sort_values(["cell", "month"])[["cell", "month", "incidents"]].itertuples(index=False)]
                   for t, g in some.groupby("crime_type")},
        # The improved model has been tested on all types together only, so single types keep the first model.
        "forecasts": {"all": {**forecast_entry(average, ours[upcoming]), "later": {m: rounded(ours[m]) for m in later}},
                      **{t: {**forecast_entry(*first_model(cube[t], months, upcoming)), "later": single(t)} for t in enough}},
        # A place just outside the squares can still name the nearest ones, but there is nothing to go to.
        "places": [{"name": p.removeprefix("the ")[0].upper() + p.removeprefix("the ")[1:], "at": at}
                   for p, at in PLACES.items() if cell_of(*at) >= 0],
        "tests": {"recent": {**phase2, **monthly("backtest.csv")}, "older": {**history, **monthly("history_backtest.csv"), "ranges": ranges},
                  "learning": {**json.loads((REPORTS / "improve_learning.json").read_text()), "final": final, "ahead": ahead_tests(),
                               "seasonal": seasonal_test()}},
    }


def release(dest=None):
    dest = dest or WEB_DATA / "release.json"
    data = build()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Forecast for {data['version']['forecastMonth']}, {dest.stat().st_size / 1e3:.0f} KB: {dest}")
    return 0
