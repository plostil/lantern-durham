"""Score the saved forecasts as the police publish each month. Follows docs/live_protocol.md."""
import hashlib
import json
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import improved as im
from .ahead import correct, share
from .config import LIVE, REPORTS
from .download import fetch, published_months
from .evaluate import slots
from .loader import raw_files
from .ranges import limits

# The forecasts and the figures used with them, as they were before any of these months was published.
FIXED = {
    "ahead_forecast_from_2026-10.csv": "508d3ddeb46468f142215cc66e528bd5b4f98fd00c34a305da2c0b27f46c1daf",
    "ahead.json": "6cddd67ca2f638f0ff57dc8ef7c10845b53e2c19383fc012fad64b6b054babb7",
}
FORECASTS, TESTS = FIXED
INCOMPLETE = 0.5  # a file with a smaller part of the expected incidents than this is not scored


def saved():
    """The saved forecasts and their tests, by month. Refuses files that have changed."""
    for name, digest in FIXED.items():
        # git may check text out with Windows line endings
        if hashlib.sha256((REPORTS / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise RuntimeError(f"{name} is not the file that was saved. A forecast that can be rewritten proves nothing.")
    return pd.read_csv(REPORTS / FORECASTS), {t["month"]: t for t in json.loads((REPORTS / TESTS).read_text())["tests"]}


def recorded(month, file):
    """Incidents in each map square, prepared as in the tests of the improved model."""
    return im.county({month: file}, [month])[0, im.map_squares()].sum(axis=1, dtype=float)


def score(actual, average, model, test):
    """Scores for one month, or None if the police file looks incomplete."""
    if actual.sum() < INCOMPLETE * average.sum():
        return None
    low, high = limits(average, test["ranges"]["bands"])
    given = high >= 0
    return {
        "month": test["month"], "lead": test["lead"], "recorded": int(actual.sum()),
        "average": round(share(average, actual), 6), "model": round(share(model, actual), 6),
        "best": round(float(np.sort(actual)[::-1][:slots(len(actual))].sum() / actual.sum()), 6),
        "expected": {"average": round(float(average.sum()), 1), "model": round(float(model.sum()), 1),
                     "corrected": round(float(correct(model, test["correction"]).sum()), 1)},
        "ranges": {"held": int(((actual >= low) & (actual <= high))[given].sum()), "forecasts": int(given.sum())},
    }


def police_file(month):
    """The first file published for a month, kept so that it can be checked. None if Durham has none yet."""
    path = LIVE / f"durham-street_{month}.zip"
    if not path.exists() and not fetch(month, month, path):
        return None
    return raw_files(LIVE).get(month)


def tally(scores):
    gap = np.array([s["model"] - s["average"] for s in scores]).round(6)
    return int((gap > 0).sum()), int((gap == 0).sum()), int((gap < 0).sum())


def render(scores, months):
    left = [m for m in months if m not in {s["month"] for s in scores}]
    name = lambda m: pd.Period(m).strftime("%B %Y")
    lines = ["# Scores for the saved forecasts", "",
             "Forecasts saved before police published the months they describe. "
             "The [rules](../docs/live_protocol.md) were fixed beforehand too.", ""]
    if scores:
        won, tied, lost = tally(scores)
        held, given = (sum(s["ranges"][k] for s in scores) for k in ("held", "forecasts"))
        lines += [f"**{len(scores)} of {len(months)} months scored. Against the 12-month average, the model won {won}, tied {tied} and lost {lost}.** "
                  "This is too few months to name a winner, and it cannot change the site's recommendation.", "",
                  "| Month | Months ahead | Average | Model | Gap, points | Best possible |", "|---|---:|---:|---:|---:|---:|",
                  *(f"| {name(s['month'])} | {s['lead']} | {s['average']:.1%} | {s['model']:.1%} | "
                    f"{(s['model'] - s['average']) * 100:+.1f} | {s['best']:.1%} |" for s in scores), "",
                  "Shares are of incidents in the 41 squares ranked highest. The best possible is what the 41 busiest squares held, known only afterwards.", "",
                  "## Counts and ranges", "",
                  "| Month | Recorded | Average expected | Model expected | Model, corrected | Counts inside the likely range |", "|---|---:|---:|---:|---:|---:|",
                  *(f"| {name(s['month'])} | {s['recorded']} | {s['expected']['average']:.0f} | {s['expected']['model']:.0f} | {s['expected']['corrected']:.0f} | "
                    f"{s['ranges']['held']} of {s['ranges']['forecasts']} |" for s in scores), "",
                  f"Over all scored months, {held / given:.0%} of counts fell inside the likely range. The aim is 80%.", ""]
    else:
        lines += ["**No month has been scored yet.** Police had not published any of them when this was last run.", ""]
    if left:
        lines += [f"Still to come: {', '.join(name(m) for m in left)}.", ""]
    return "\n".join(lines + ["Update this with `python -m lantern score`. A month is scored once and never again."]) + "\n"


def live():
    forecasts, tests = saved()
    path = REPORTS / "live_scores.json"
    scores = json.loads(path.read_text()) if path.exists() else []
    published = published_months()
    for month in tests:
        if month in {s["month"] for s in scores} or month not in published:
            continue
        file = police_file(month)
        if file is None:
            print(f"{month}: Durham's file is not out yet.")
            continue
        found = score(recorded(month, file), forecasts["average"].to_numpy(), forecasts[f"model_{month}"].to_numpy(), tests[month])
        if found is None:
            print(f"{month}: the police file looks incomplete, so it is not scored. Move it out of {LIVE} to try a newer one.")
            continue
        scores.append({**found, "sha256": file[1], "scored": datetime.now(timezone.utc).strftime("%Y-%m-%d")})
        print(f"{month}: average {found['average']:.1%}, model {found['model']:.1%} of {found['recorded']} incidents.")
    scores.sort(key=lambda s: s["month"])
    path.write_text(json.dumps(scores, indent=1) + "\n")
    (REPORTS / "live_results.md").write_text(render(scores, list(tests)), encoding="utf-8")
    print(f"{len(scores)} of {len(tests)} months scored. The latest month published is {max(published)}.")
    return 0
