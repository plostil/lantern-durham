"""Phase 2: test the model against the baselines and write the results."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import model_report
from .config import DEPRIVATION, N_CELLS, NX, NY, PROCESSED, PROTOTYPE, REPORTS, ROOT
from .download import download_deprivation
from .evaluate import (TEST_MONTHS, backtest, by_group, by_type, decide, flagged, gap_interval, importance,
                       slots, summary)
from .loader import month_range
from .model import BENCHMARK, LOOKBACK, MAIN, forecast

GROUPS = {"1 Most deprived 30%": (1, 3), "2 Middle 40%": (4, 7), "3 Least deprived 30%": (8, 10)}


def load():
    df = pd.read_parquet(PROCESSED / "monthly_counts.parquet")
    df = df[df["in_default_forecast"]]
    months = sorted(df["month"].unique())
    if months != month_range(months[0], months[-1]):
        raise ValueError("There are missing months. The model needs an unbroken run.")
    if len(months) < LOOKBACK + 12 + TEST_MONTHS:
        raise ValueError(f"{len(months)} months found; {LOOKBACK + 12 + TEST_MONTHS} are needed.")
    grid = lambda d: d.pivot_table(index="month", columns="cell", values="incidents", aggfunc="sum").to_numpy(float)
    counts = grid(df)
    empty = [m for m, row in zip(months, counts) if not row.any()]
    if empty:
        raise ValueError(f"No incidents at all in {', '.join(empty)}. The police file is probably incomplete.")
    return months, counts, {t: grid(d) for t, d in df.groupby("crime_type")}


def prototype_model(counts, months, test=TEST_MONTHS):
    """Forecasts from the prototype's own JavaScript model, or None without Node.js."""
    node = shutil.which("node")
    if not node:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "in.json"
        path.write_text(json.dumps({"nx": NX, "ny": NY, "first": int(months[0][5:]), "counts": counts.tolist(),
                                    "months": list(range(len(months) - test, len(months))), "fit": True}))
        run = subprocess.run([node, str(ROOT / "tests" / "prototype_model.cjs"), str(PROTOTYPE), str(path)],
                             capture_output=True, text=True, timeout=300)
    if run.returncode:
        raise RuntimeError(run.stderr.strip())
    return np.array([r["forecast"] for r in json.loads(run.stdout)])


def prototype_decision(counts, months, scores):
    p = prototype_model(counts, months)
    if p is None:
        return None
    k, rows = slots(N_CELLS), scores[scores["method"] == BENCHMARK]
    mine = rows.assign(method=MAIN, caught_share=[
        (flagged(v, k) * a).sum() / a.sum() for v, a in zip(p, counts[-len(p):])])
    return decide(pd.concat([rows, mine]))


def square_groups():
    """Deprivation group of each square, from the neighbourhood of most of its incidents."""
    if not DEPRIVATION.exists():
        return None
    imd = pd.read_csv(DEPRIVATION)
    code = next(c for c in imd if c.startswith("LSOA code"))
    decile = next(c for c in imd if "Index of Multiple Deprivation" in c and "Decile" in c)
    inc = pd.read_parquet(PROCESSED / "incidents.parquet")
    lsoa = inc.groupby("cell")["lsoa_code"].agg(lambda s: s.mode().iloc[0])
    d = lsoa.map(imd.set_index(code)[decile])
    if d.isna().any():
        raise ValueError(f"{int(d.isna().sum())} squares have a neighbourhood code missing from the deprivation file.")
    out = np.full(N_CELLS, "", dtype=object)
    for name, (lo, hi) in GROUPS.items():
        out[d.index[d.between(lo, hi)]] = name
    return out


def phase2():
    months, counts, cube = load()
    try:
        download_deprivation()
    except OSError as e:
        print(f"Deprivation check not run: the file could not be downloaded ({e}).")
    group = square_groups()
    print(f"Testing on {TEST_MONTHS} months, training again for each...")
    scores, forecasts = backtest(counts, months)
    verdict = decide(scores)
    results = {
        "months": months, "scores": scores, "summary": summary(scores), "verdict": verdict,
        "interval": gap_interval(verdict["gaps"]),
        "prototype": prototype_decision(counts, months, scores),
        "types": by_type(cube, months, sorted(cube)),
        "importance": importance(counts, months),
        "groups": None if group is None else by_group(counts[-TEST_MONTHS:], forecasts, group),
    }
    upcoming = str(pd.Period(months[-1]) + 1)
    out = pd.DataFrame({"cell": range(N_CELLS), "month": upcoming})
    for name, column in ((BENCHMARK, "average_12_month"), (MAIN, "model")):
        out[column] = forecast(name, counts, [*months, upcoming], len(months))
    out["recommended"] = out["model" if verdict["use"] == MAIN else "average_12_month"]
    out["recommended_method"] = verdict["use"]
    out.to_parquet(PROCESSED / "forecast.parquet", index=False)

    REPORTS.mkdir(exist_ok=True)
    s = results["summary"]
    (REPORTS / "phase2_summary.json").write_text(json.dumps({
        "from": months[-TEST_MONTHS], "to": months[-1],
        "verdict": {k: verdict[k] for k in ("wins", "ties", "losses", "months", "needed", "use")},
        "share": {m: round(float(v), 6) for m, v in s["mean"].items()},
        "groups": None if group is None else [
            {"group": g["group"][2:], "method": g["method"], **{k: round(float(g[k]), 6) for k in (
                "flagged", "recorded", "per_month", "busiest_month", "busiest_year", "right")}}
            for g in results["groups"].to_dict("records")],
    }, indent=2) + "\n")
    scores.round(6).to_csv(REPORTS / "backtest.csv", index=False)
    model_report.chart(results, REPORTS / "backtest.png")
    (REPORTS / "model_results.md").write_text(model_report.results(results), encoding="utf-8")
    (REPORTS / "model_summary.md").write_text(model_report.one_page(results), encoding="utf-8")
    print(f"{MAIN} won {verdict['wins']} of {verdict['months']} months; {verdict['needed']} were needed. "
          f"Use: {verdict['use']}.")
    return 0
