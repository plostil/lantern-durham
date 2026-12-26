"""Write the data quality report from computed results only."""
import pandas as pd

from .config import CRIME_TYPES, N_CELLS, POLICE_LED, RESUBMITTED
from .loader import month_range

REASONS = ["bad month", "missing crime type", "missing location", "outside the map",
           "identical row with the same crime ID"]


def name(month):
    return pd.Period(month).strftime("%B %Y")


def n(v):
    return f"{int(v):,}"


def pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "0.0%"


def table(head, rows, right=1):
    line = lambda r: "| " + " | ".join(str(c) for c in r) + " |"
    rule = ["---" if i < right else "---:" for i in range(len(head))]
    return "\n".join([line(head), line(rule), *map(line, rows)])


def unusual(counts, types):
    """Month and type totals far from that type's own median (modified z-score above 3.5)."""
    out = []
    for t in types:
        s = counts[t]
        mad = (s - s.median()).abs().median()
        if s.mean() < 20 or mad == 0:
            continue
        z = 0.6745 * (s - s.median()) / mad
        out += [(m, t, int(s[m]), s.median(), float(z[m])) for m in s.index[z.abs() > 3.5]]
    return sorted(out, key=lambda r: -abs(r[4]))


def quality(raw, incidents, status, files):
    months = list(files)
    span = month_range(months[0], months[-1])
    kept = status.eq("kept")
    has_id = raw["Crime ID"].ne("")
    published = [c for c in raw.columns if c != "file_month"]
    shared = raw[has_id & raw["Crime ID"].duplicated(keep=False)]
    points = incidents.groupby(["longitude", "latitude"]).size().sort_values(ascending=False)
    by_type = (incidents.groupby(["month", "crime_type"]).size().unstack(fill_value=0)
               .reindex(span, fill_value=0))
    per_cell = incidents[incidents["in_default_forecast"]].groupby("cell").size().sort_values(ascending=False)
    top = round(N_CELLS * .05)
    return {
        "months": months, "span": span,
        "missing_months": [m for m in span if m not in files],
        "wrong_file": int(raw["Month"].ne(raw["file_month"]).sum()),
        "status": status.value_counts().reindex(["kept", *REASONS], fill_value=0),
        "raw_rows": len(raw),
        "unknown_types": sorted(set(raw["Crime type"]) - set(CRIME_TYPES) - {""}),
        "no_id": int((~has_id).sum()),
        "no_id_types": sorted(raw.loc[~has_id, "Crime type"].unique()),
        "no_id_repeats": int(raw[~has_id].duplicated(published).sum()),
        "no_id_repeats_map": int(raw[~has_id & kept].duplicated(published).sum()),
        "no_id_map": int((~has_id & kept).sum()),
        "shared_ids": shared["Crime ID"].nunique(),
        "shared_ids_map": shared.loc[kept.reindex(shared.index), "Crime ID"].nunique(),
        "points": len(points), "point_cells": incidents["cell"].nunique(),
        "top10_points": int(points.head(10).sum()),
        "top_cells": int(per_cell.head(top).sum()), "top": top,
        "default_total": int(per_cell.sum()),
        "places": raw[kept].groupby("Location").size().sort_values(ascending=False),
        "by_type": by_type, "unusual": unusual(by_type, by_type.columns),
    }


def render(q, source, comparison=None, months_compared=None, comparison_error=None):
    s, total, kept = q["status"], q["raw_rows"], q["status"]["kept"]
    monthly = q["by_type"].sum(axis=1)
    ok = comparison is not None and comparison_error is None and bool(
        (comparison["loader"].eq(comparison["prototype"]) & comparison["months_different"].eq(0)
         & comparison["squares_different"].eq(0)).all())
    if comparison is None:
        verdict = f"**Not run.** {comparison_error or ''}".strip()
    elif ok:
        verdict = "**They match**, for every crime type, month and square."
    else:
        verdict = "**They do not match.** See the table below."

    led = q["by_type"].reindex(columns=list(POLICE_LED), fill_value=0).to_numpy().sum()
    out = [
        "# Data quality report",
        "Real recorded crime from data.police.uk, not sample data. Independent project, not a Durham "
        "Constabulary service. Counts are recorded incidents, not risk per person.",
        "## Summary",
        table(["Check", "Result"], [
            ["Period", f"{name(q['span'][0])} to {name(q['span'][-1])}"],
            ["Months present", f"{len(q['months'])} of {len(q['span'])}"],
            ["Rows in the Durham Constabulary files", n(total)],
            ["Incidents inside the map", f"{n(kept)} ({pct(kept, total)})"],
            ["Of those, used by the default forecast", n(q["default_total"])],
            ["Loader against prototype", verdict],
        ], right=2),
        "## What happened to every row",
        table(["Outcome", "Rows", "Share"],
              [["Kept" if k == "kept" else k[0].upper() + k[1:], n(v), pct(v, total)] for k, v in s.items()]
              + [["**Total**", f"**{n(s.sum())}**", "100.0%"]]),
        "Most rows fall outside because the force covers all of County Durham and Darlington, while the map "
        "covers a 7 km by 7.25 km area around Durham City.",
        "## Checks",
        "**Missing months.** " + (", ".join(map(name, q["missing_months"])) or "None") + ". "
        + (f"{n(q['wrong_file'])} rows sit in the wrong month's file." if q["wrong_file"]
           else "Every row sits in the file for its own month."),
        "**Crime types.** " + (f"Not recognised: {', '.join(q['unknown_types'])}." if q["unknown_types"]
                                else "All are standard police.uk categories."),
        f"**Duplicates with a crime ID.** {n(s['identical row with the same crime ID'])} identical rows were "
        f"removed. {n(q['shared_ids'])} crime IDs appear on more than one row with different details, such as "
        f"the outcome or location ({n(q['shared_ids_map'])} of them inside the map). Those rows were kept.",
        f"**Repeats without a crime ID.** {n(q['no_id'])} rows have no ID (type: "
        f"{', '.join(q['no_id_types']).lower() or 'none'}). Of these, {n(q['no_id_repeats'])} look the same as an "
        f"earlier row, {n(q['no_id_repeats_map'])} of them inside the map. They were kept: with only a month "
        "and a shared map point published, a true duplicate can't be told apart from a second incident.",
        "**Resubmitted months.** Durham has resubmitted data for "
        + ", ".join(f"{name(m)} ({n(monthly[m])})" for m in RESUBMITTED if m in monthly.index)
        + f". Incidents inside the map are in brackets; all months range from {n(monthly.min())} "
        f"({name(monthly.idxmin())}) to {n(monthly.max())} ({name(monthly.idxmax())}).",
        "**Unusual totals.** " + ("; ".join(
            f"{t} in {name(m)}, {v} against a typical {med:.0f}" for m, t, v, med, _ in q["unusual"])
            + ". These were kept, and the data does not say why they differ." if q["unusual"]
            else "No crime type has a month far from its own typical level."),
    ]
    out.append("## Loader against prototype")
    if comparison is None:
        out.append(verdict)
    else:
        out += [
            "Both read the same raw files. Prototype totals were read from its own page in a browser, before "
            f"any duplicates were removed, for {len(months_compared)} months. Square counts came from its "
            "internal grid.",
            table(["View", "Loader", "Prototype", "Months that differ", "Square-months that differ"],
                  [[r.view, n(r.loader), n(r.prototype), r.months_different, r.squares_different]
                   for r in comparison.itertuples()]),
        ]
    out += [
        "## What this means for Phase 2",
        f"- **Few distinct locations.** Published locations are moved to shared map points. Inside the map there "
        f"are only {n(q['points'])} points, in {n(q['point_cells'])} of {N_CELLS} squares. The other "
        f"{n(N_CELLS - q['point_cells'])} squares recorded nothing in any month, so scores should also be "
        "reported on the active squares alone.",
        f"- **The simple average will be hard to beat.** Over the whole period, the busiest {q['top']} squares "
        f"(5%) hold {pct(q['top_cells'], q['default_total'])} of default-forecast incidents. The ten busiest map "
        f"points alone hold {pct(q['top10_points'], kept)} of all incidents inside the map.",
        "- **Some busy points are institutions.** The most common location labels are "
        + ", ".join(f"{k.replace('On or near ', '')} ({n(v)})" for k, v in q["places"].head(6).items())
        + ". Where a label is a site such as a prison or hospital, its count may say more about that site than about "
        "the streets around it.",
        f"- **Drugs and weapons stay out by default.** The clean data keeps {n(led)} of these records, flagged, "
        "so the choice can be tested.",
        f"- **Short history.** With 12 months of look-back, {max(0, len(q['span']) - 12)} months remain for training "
        "and testing.",
        "## Limits",
        "- British Transport Police publish separately and are not loaded, so crimes they recorded at Durham "
        "station may be missing.",
        "- The data gives the month, not the day or time.",
        "- Recorded crime is not all crime: it depends on what people report and how it is recorded.",
        "## Incidents inside the map",
    ]
    bt = q["by_type"]
    out.append(table(["Crime type", "Total", "Monthly average", "Lowest month", "Highest month"],
                     [[t + (" *" if t in POLICE_LED else ""), n(bt[t].sum()), f"{bt[t].mean():.1f}",
                       bt[t].min(), bt[t].max()] for t in bt.sum().sort_values(ascending=False).index]))
    out.append("\\* Left out of the default forecast.")
    out.append(table(["Month", "Incidents", "Default forecast"],
                     [[name(m), n(monthly[m]), n(monthly[m] - sum(bt[t][m] for t in POLICE_LED if t in bt))]
                      for m in bt.index]))
    out += [
        "## Source",
        f"Street-level crime, Durham Constabulary, [data.police.uk](https://data.police.uk/data/)"
        + (f", downloaded {source['downloaded']}" if source.get("downloaded") else "")
        + ". Contains public sector information licensed under the "
        "[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). "
        "File checksums are in `raw_manifest.json`.",
    ]
    return "\n\n".join(out).replace("\n\n- ", "\n- ").replace("## What this means for Phase 2\n- ", "## What this means for Phase 2\n\n- ").replace("## Limits\n- ", "## Limits\n\n- ") + "\n"
