"""Write the one file of figures that the app shows. The app itself never trains a model."""
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
import sklearn

from .config import (KX, KY, LAT0, LON0, N_CELLS, NX, NY, PLACES, POLICE_LED, PROCESSED, REPORTS, ROOT, SIDE, WEB_DATA)
from .evaluate import by_type, importance, slots
from .loader import cell_of, raw_files, read_raw
from .model import BENCHMARK, LEARNERS, LOOKBACK, MAIN, boosted_trees, features, fit, forecast
from .phase2 import load

TOP, NEXT = slots(N_CELLS), round(N_CELLS * .15)


def reference(cell):
    """Grid reference: column letter then row number, such as L14."""
    x, y = cell % NX, cell // NX
    return ("" if x < 26 else "A") + chr(65 + x % 26) + str(y + 1)


def nearest(cell):
    x, y = (cell % NX + .5) * SIDE, (cell // NX + .5) * SIDE
    return min(PLACES, key=lambda p: np.hypot((PLACES[p][0] - LON0) * KX - x, (LAT0 - PLACES[p][1]) * KY - y))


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


def forecast_entry(counts, months, upcoming):
    average, model = (forecast(m, counts, [*months, upcoming], len(months)) for m in (BENCHMARK, MAIN))
    care = shaded(average, TOP)
    return {
        "average": [round(float(v), 4) for v in average], "model": [round(float(v), 4) for v in model],
        "averageRank": ranks(average).tolist(), "modelRank": ranks(model).tolist(),
        "level": np.where(care, 2, np.where(shaded(average, NEXT), 1, 0)).tolist(),
    }


STEPS = [1, 2, 5, 10, 20, 40, 70]


def growing(counts, months, upcoming):
    """The forecast for every square after the first few trees, then more, up to the finished model."""
    model = fit(LEARNERS[MAIN], counts, [*months, upcoming], len(months))
    after = list(model.staged_predict(features(counts, [*months, upcoming], len(months))))
    if len(after) != STEPS[-1]:
        raise ValueError(f"The model has {len(after)} trees, so STEPS needs changing.")
    return {"steps": STEPS, "forecast": [[round(float(v), 2) for v in after[s - 1]] for s in STEPS]}


def monthly(name):
    """Share of incidents caught in each test month, and the most that 41 squares could have caught."""
    s = pd.read_csv(REPORTS / name)
    w = s.pivot(index="month", columns="method", values="caught_share")
    best = s[s["method"].eq(BENCHMARK)].set_index("month")["best_possible_share"]
    return {"monthly": [{"month": m, "average": round(float(w.at[m, BENCHMARK]), 6), "model": round(float(w.at[m, MAIN]), 6)} for m in w.index],
            "best": round(float(best.mean()), 6)}


def learning(counts, months, upcoming):
    """What the model learned from, and how much its catch falls when each input is shuffled between squares."""
    used = importance(counts, months)
    return {"trees": boosted_trees().max_iter, "months": len(months) - LOOKBACK, "examples": (len(months) - LOOKBACK) * counts.shape[1],
            "inputs": [{"name": name, "drop": round(float(v), 6)} for name, v in used.items()],
            "growing": growing(counts, months, upcoming)}


def model_commit():
    """The commit that last changed the model code, or None if git cannot tell or changes are not yet committed."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()
    try:
        if git("rev-parse", "--is-shallow-repository") == "true":
            return None  # the history is cut short, so git would name the wrong commit
        path = "src/lantern/model.py"
        return None if git("status", "--porcelain", "--", path) else git("log", "-1", "--format=%H", "--", path)[:12] or None
    except (OSError, subprocess.CalledProcessError):
        return None


def data_checksum():
    """One SHA-256 over the checksums of the police files, in month order."""
    files = json.loads((REPORTS / "raw_manifest.json").read_text())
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
    entry = forecast_entry(counts, months, upcoming)
    if not np.allclose(saved["average_12_month"], entry["average"], atol=1e-4) \
            or not np.allclose(saved["model"], entry["model"], atol=1e-4):
        raise RuntimeError("The saved forecast is out of date. Run `python -m lantern phase2` first.")
    site = sites(read_raw(raw_files()), months)
    return {
        "source": {
            "figures": "Contains public sector information licensed under the Open Government Licence v3.0: "
                       "data.police.uk and the English Indices of Deprivation 2025",
            "places": "© OpenStreetMap contributors, Open Database License (ODbL) 1.0",
        },
        "version": {"forecastMonth": upcoming, "firstMonth": months[0], "lastMonth": months[-1],
                    "recommended": "average" if phase2["verdict"]["use"] == BENCHMARK else "model",
                    "method": f"Gradient-boosted trees with a Poisson loss, scikit-learn {sklearn.__version__}",
                    "code": model_commit(), "data": data_checksum()},
        "grid": {"columns": NX, "rows": NY, "west": LON0, "north": LAT0, "width": SIDE / KX, "height": SIDE / KY},
        "squares": [{"ref": reference(c), "near": nearest(c), **({"site": site[c]} if c in site else {})} for c in range(N_CELLS)],
        "months": months,
        "types": [{"name": t, "policeLed": t in POLICE_LED, "forecast": t in enough,
                   "testIncidents": None if t in POLICE_LED else int(tests.loc[t, "incidents"])} for t in types],
        "counts": {t: [[int(c), month_index[m], int(k)] for c, m, k in
                       g.sort_values(["cell", "month"])[["cell", "month", "incidents"]].itertuples(index=False)]
                   for t, g in some.groupby("crime_type")},
        "forecasts": {"all": entry, **{t: forecast_entry(cube[t], months, upcoming) for t in enough}},
        # A place just outside the squares can still name the nearest ones, but there is nothing to go to.
        "places": [{"name": p.removeprefix("the ")[0].upper() + p.removeprefix("the ")[1:], "at": at}
                   for p, at in PLACES.items() if cell_of(*at) >= 0],
        "tests": {"recent": {**phase2, **monthly("backtest.csv")}, "older": {**history, **monthly("history_backtest.csv"), "ranges": ranges},
                  "learning": learning(counts, months, upcoming)},
    }


def release(dest=None):
    dest = dest or WEB_DATA / "release.json"
    data = build()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Forecast for {data['version']['forecastMonth']}, {dest.stat().st_size / 1e3:.0f} KB: {dest}")
    return 0
