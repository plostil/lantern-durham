"""Write the retest report and chart from computed results only."""
from .model import BENCHMARK, MAIN
from .model_report import BLUE, GRID, INK, MUTED, NOTICE, ORANGE, plt, points, record, share
from .report import n, name, table

LONG = "All earlier months"
WORDS = {"model": "Model better", "average": "Average better", "tie": "Tie"}


def chart(r, path):
    """Left: yearly averages for two methods. Right: gap and interval overall and for each lead."""
    y = r["years"]
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.4), width_ratios=[1.25, 1])
    x = range(len(y))
    a.plot(x, y["average"] * 100, "-o", color=ORANGE, lw=2, ms=7, label="12-month average")
    a.plot(x, y["model"] * 100, "-o", color=BLUE, lw=2, ms=7, mec="white", mew=1.2, label="Machine learning model")
    a.set_xticks(x, [k if m == 12 else f"{k}\n({m:.0f} mo.)" for k, m in y["months"].items()])
    a.set_ylabel("Share of incidents caught (%)")
    a.set_title("Year by year, the two are almost the same", loc="left", fontsize=12, fontweight="bold")
    a.legend(frameon=False, loc="lower right")
    a.margins(y=.25)
    a.grid(axis="y", color=GRID, lw=.8)
    rows = [("All types", r["verdict"]), *r["leads"].items()]
    b.axvline(0, color=MUTED, lw=1)
    for i, (_, v) in enumerate(reversed(rows)):
        up = .12
        b.plot([v["low"] * 100, v["high"] * 100], [i + up] * 2, color=ORANGE, lw=2)
        b.plot(v["mean_gap"] * 100, i + up, "o", color=ORANGE, ms=8, label="Against the 12-month average" if i == 0 else None)
        lo, hi = v["long_interval"]
        b.plot([lo * 100, hi * 100], [i - .12] * 2, color=MUTED, lw=2)
        b.plot(v["long_gap"] * 100, i - .12, "s", color=MUTED, ms=7,
               label="Against all earlier months" if i == 0 else None)
    b.set_yticks(range(len(rows)), [k for k, _ in reversed(rows)])
    b.set_ylim(-.6, len(rows) - .1)
    b.set_xlabel("Model's lead in percentage points.\nLine: 95% interval for all types, 98.3% for the rest.")
    b.set_title("The lead depends on the average used", loc="left", fontsize=12, fontweight="bold")
    b.legend(frameon=False, loc="upper right", fontsize=9)
    b.grid(axis="x", color=GRID, lw=.8)
    for ax in (a, b):
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    fig.tight_layout(w_pad=3)
    fig.savefig(path, dpi=200, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def interval(lo, hi):
    return f"{points(lo)} to {points(hi)}"


def results(r):
    v, c, s = r["verdict"], r["without_change"], r["summary"]
    answer = {"tie": "**The model and the 12-month average tie again, so use the average.**",
              "model": "**The model is better than the 12-month average.**",
              "average": "**The 12-month average is better than the model.**"}[v["result"]]
    first, last = v["gaps"].index[0], v["gaps"].index[-1]
    confirmed = [k for k, d in r["leads"].items() if d["result"] == "model"]
    matched = [k for k in confirmed if r["leads"][k]["long_interval"][0] <= 0]
    out = [
        "# Retest on older data", NOTICE, "## Verdict",
        f"{answer} Over {v['months']} months, {name(first)} to {name(last)}, the model had {record(v)}. It needed "
        f"{v['needed']} wins and an interval entirely above zero. The average gap was {100 * v['mean_gap']:+.2f} percentage "
        f"points, with a 95% interval of {100 * v['low']:+.2f} to {100 * v['high']:+.2f}.",
        "No machine learning model here had been scored on these months before. The [rules](../docs/history_protocol.md) were committed "
        "before the older files were downloaded, and nothing was tuned. The last 24 test months were already on hand from "
        "Phase 1 and were used for training in Phase 2, but not scored.",
        "![Yearly results for the model and the 12-month average, and the gap for each crime type tested](history.png)",
        "## Leads from Phase 2",
        table(["Crime type", "Test incidents", "12-month average", "Model", "Won, tied, lost", "Gap", "98.3% interval",
               "Result under the rule"],
              [[k, n(d["incidents"]), share(d[BENCHMARK]), share(d[MAIN]), f"{d['wins']}, {d['ties']}, {d['losses']}",
                points(d["mean_gap"]), interval(d["low"], d["high"]), WORDS[d["result"]]]
               for k, d in r["leads"].items()], text=("Won, tied, lost", "98.3% interval", "Result under the rule")),
        (f"The model beat the 12-month average for {' and '.join(k.lower() for k in confirmed)}." if confirmed else
         "The model did not beat the 12-month average for any of them."),
        "### Where does the gain come from?",
        table(["Crime type", "Model's gap to the 12-month average", "Same, without nearby squares", "98.3% interval"],
              [[k, points(d["mean_gap"]), points(d["plain_gap"]), interval(*d["plain_interval"])]
               for k, d in r["leads"].items()], text=("98.3% interval",)),
        "Two of the model's eight inputs describe neighbouring squares. The second column removes them. "
        + ("The gain disappears, so it depends on what happens nearby, which the 12-month average ignores."
           if all(d["plain_interval"][0] <= 0 for d in r["leads"].values()) else "Some of the gain remains."),
        "### Is machine learning needed for it?",
        table(["Crime type", "Average of all earlier months", "Model", "Model's gap", "98.3% interval"],
              [[k, share(d[LONG]), share(d[MAIN]), points(d["long_gap"]), interval(*d["long_interval"])]
               for k, d in r["leads"].items()], text=("98.3% interval",)),
        ("**Not shown.** A plain average of all earlier months scored slightly higher for "
         f"{' and '.join(k.lower() for k in matched)}, within the margin of error. It gets there differently, by using a "
         "longer record of each square." if confirmed and matched == confirmed
         and all(r["leads"][k]["long_gap"] < 0 for k in matched) else
         "The table compares the model with a longer average."),
        f"For all crime types together the longer average is the weaker one: the model led it by "
        f"{points(v['long_gap'])} points ({interval(*v['long_interval'])}). So no single simple method is best everywhere.",
        "Both of these checks were added after the leads were scored, so they explain the result but are not part of the "
        "rules.",
        "## All methods",
        table(["Method", "Share caught", "Month-to-month spread (SD)", "Lowest", "Highest", "Active squares only",
               "Expected against recorded"],
              [[m, share(d["mean"]), f"{100 * d['sd']:.1f}", share(d["low"]), share(d["high"]), share(d["active"]),
                f"{100 * (d['expected'] / d['recorded'] - 1):+.1f}%"] for m, d in s.iterrows()]),
        "## By year",
        table(["Year", "Months", "12-month average", "Model", "Gap", "Months won"],
              [[k, round(d["months"]), share(d["average"]), share(d["model"]), points(d["gap"]), round(d["won"])]
               for k, d in r["years"].iterrows()]),
        "## Without the map point change",
        f"The police moved their map points in July 2022. Leaving out July 2022 to June 2023, the model had {record(c)} over "
        f"{c['months']} months, with an average gap of {100 * c['mean_gap']:+.2f} points ({100 * c['low']:+.2f} to "
        f"{100 * c['high']:+.2f}): {WORDS[c['result']].lower()}.",
        "## Limits",
        f"- Based on {n(r['incidents'])} incidents over {len(r['months'])} months. Drugs and weapons offences are left out.\n"
        "- 2020 and 2021 include COVID-19 restrictions.\n"
        "- More rows had no published location between 2014 and 2016 than later. They can't be mapped.\n"
        "- Recorded crime depends on what people report and how it is recorded.",
        "Police data: data.police.uk archives, under the [Open Government Licence v3.0]"
        "(https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Checksums are in "
        "`history_manifest.json`.",
    ]
    return "\n\n".join(out) + "\n"
