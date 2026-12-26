"""Write the Phase 2 results, one-page summary and chart from computed results only."""
import matplotlib
import pandas as pd

from .evaluate import MIN_INCIDENTS, slots, wide
from .model import BENCHMARK, LOOKBACK, MAIN
from .report import n, name, table

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

NOTICE = ("Real recorded crime from data.police.uk, not sample data. Independent project, not a Durham Constabulary "
          "service. Counts are recorded incidents, not risk per person.")
INK, MUTED, GRID, BLUE, ORANGE = "#191919", "#666666", "#e4e4e4", "#257de0", "#f47230"


def share(v):
    return "n/a" if pd.isna(v) else f"{100 * v:.1f}%"


def points(v):
    text = f"{100 * v:+.1f}"
    return "0.0" if float(text) == 0 else text


def record(d):
    return f"{d['wins']} won, {d['ties']} tied, {d['losses']} lost"


def chart(r, path):
    """Left: each method's average and range. Right: the main model's gap to the benchmark, by month."""
    s, gaps = r["summary"].iloc[::-1], r["verdict"]["gaps"] * 100
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.6), width_ratios=[1, 1.15])
    y = range(len(s))
    a.hlines(y, s["low"] * 100, s["high"] * 100, color="#b8cfe8", lw=2)
    a.plot(s["mean"] * 100, y, "o", color=BLUE, ms=8)
    for i, v in enumerate(s["mean"] * 100):
        a.annotate(f"{v:.1f}%", (v, i), (0, 8), textcoords="offset points", ha="center", color=INK)
    a.set_yticks(y, s.index)
    a.set_ylim(-.5, len(s) - .4)
    a.set_xlabel("Share of incidents in the top 5% of squares.\nDot: average. Line: lowest to highest month.")
    a.set_title("The top four methods are almost level" if s["mean"].iloc[-1] - s["mean"].iloc[-4] < .01
                else "Average result by method", loc="left", fontsize=12, fontweight="bold")
    a.grid(axis="x", color=GRID, lw=.8)
    b.bar(range(len(gaps)), gaps, width=.62, color=[BLUE if v > 0 else ORANGE for v in gaps])
    for i, v in enumerate(gaps):
        b.annotate("0" if v == 0 else f"{v:+.1f}", (i, v), (0, 4 if v >= 0 else -13),
                   textcoords="offset points", ha="center", fontsize=9)
    b.axhline(0, color=MUTED, lw=1)
    labels = [pd.Period(m).strftime("%b") + (f"\n{m[:4]}" if i == 0 or m.endswith("-01") else "")
              for i, m in enumerate(gaps.index)]
    b.set_xticks(range(len(gaps)), labels)
    b.margins(y=.18)
    b.set_ylabel("Percentage points (below 0: average did better)")
    b.set_title("Model's lead over the 12-month average", loc="left", fontsize=12, fontweight="bold")
    b.grid(axis="y", color=GRID, lw=.8)
    for ax in (a, b):
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    fig.tight_layout(w_pad=3)
    fig.savefig(path, dpi=200, facecolor="white", metadata={"Software": None})
    plt.close(fig)


def verdict_text(r):
    d, (lo, hi) = r["verdict"], r["interval"]
    won = d["use"] == MAIN
    out = (f"**Use the {'machine learning model' if won else '12-month average'}.** The machine learning model beat "
           f"the 12-month average in {d['wins']} of {d['months']} test months ({record(d)}). The rule, fixed before "
           f"testing, needed {d['needed']}.")
    out += (f" The average gap was {points(d['mean_gap'])} percentage points, with a 95% interval of {points(lo)} to "
            f"{points(hi)}" + (", so the two are too close to separate." if lo <= 0 <= hi else "."))
    return out


def prototype_text(r):
    p = r["prototype"]
    if p is None:
        return "The prototype's own model was not run, because Node.js was not found."
    return (f"The prototype's own JavaScript version of the model, given the same inputs and months, had {record(p)} "
            f"(average gap {points(p['mean_gap'])} points). "
            + ("That would have passed the rule. " if p["use"] == MAIN else "That would also have failed the rule. ")
            + "The official result is the Python model named in the protocol."
            + (" When small coding differences change the verdict, neither version is clearly better than the average."
               if p["use"] != r["verdict"]["use"] else ""))


def group_name(g):
    return g[2:]


def results(r):
    s, w = r["summary"], wide(r["scores"]) * 100
    order = list(s.index)
    best = r["scores"].groupby("month")["best_possible_share"].first().mean()
    types = r["types"]
    good = types[types["enough"]]
    out = [
        "# Model test results", NOTICE, "## Verdict", verdict_text(r), prototype_text(r),
        "![Average result by method, and monthly gap between the model and the average](backtest.png)",
        "## Method",
        f"Each of the {r['verdict']['months']} test months was forecast by a model trained on earlier months only. "
        "The rules are in [the protocol](../docs/phase2_protocol.md), committed before any model was scored. One "
        "numerical correction was made afterwards. It is recorded there with the results before and after, and did not "
        "change the verdict.",
        "## Average results",
        table(["Method", "Share caught", "Month-to-month spread (SD)", "Lowest", "Highest", "Active squares only",
               "Poisson deviance"],
              [[m, share(v["mean"]), f"{100 * v['sd']:.1f}", share(v["low"]), share(v["high"]), share(v["active"]),
                f"{v['deviance']:.3f}"] for m, v in s.iterrows()]),
        f"Share caught: incidents that fell in the {slots(812)} squares ranked highest. Picking squares at random would "
        f"catch about {100 * slots(812) / 812:.0f}%. Picking them with hindsight would catch {share(best)}, so no method "
        "could do better than that. Lower deviance is better; it depends on "
        "how forecasts of exactly zero are treated (here, as 0.001), so the share caught is the fairer guide.",
        "## Month by month",
        table(["Month", *order], [[name(m), *(f"{v[c]:.1f}%" for c in order)] for m, v in w.iterrows()]),
        "## Expected against recorded",
        table(["Method", "Expected, all squares", "Recorded", "Difference", "Expected, flagged squares", "Recorded there",
               "Difference"],
              [[m, n(v["expected"]), n(v["recorded"]), f"{100 * (v['expected'] / v['recorded'] - 1):+.1f}%",
                n(v["flagged_expected"]), n(v["flagged_recorded"]),
                f"{100 * (v['flagged_expected'] / v['flagged_recorded'] - 1):+.1f}%"] for m, v in s.iterrows()]),
        "## By crime type",
        table(["Crime type", "Test incidents", "12-month average", "Model", "Won", "Tied", "Lost", "Reading"],
              [[t["type"], n(t["incidents"]), share(t["benchmark"]), share(t["model"]), t["wins"], t["ties"],
                t["losses"], "Too few incidents" if not t["enough"] else
                "Too close to call" if (t["use"] == MAIN) != (t["model"] > t["benchmark"]) else
                "Model ahead" if t["use"] == MAIN else "Use the average"] for _, t in types.iterrows()], text=("Reading",)),
        "Months with no incidents of a type are left out, so some rows add up to fewer than 12. "
        f"Types with fewer than {MIN_INCIDENTS} test incidents are marked as too few. \"Model ahead\" means it won at "
        "least 7 months and had the higher average; \"too close to call\" means those two disagree. With "
        f"{len(good)} types tested at once, some will look good by chance, so these are leads to test on new months, "
        "not proof.",
        "## What the model relies on",
        table(["Input", "Points lost when shuffled"], [[k, f"{100 * v:.1f}"] for k, v in r["importance"].items()]),
        "Each input was shuffled between squares in the test months. Time of year and city-wide level are the same for "
        "every square, so they can change the expected totals but this test can't detect that.",
        "## Deprivation",
    ]
    if r["groups"] is None:
        out.append("Not run: the deprivation file was not available.")
    else:
        g = r["groups"]
        out += [
            table(["Neighbourhood group", "Method", "Active squares", "Share of flagged squares", "Share of incidents",
                   "Expected / recorded"],
                  [[group_name(v["group"]), v["method"], v["squares"], share(v["flagged"]), share(v["recorded"]),
                    f"{v['ratio']:.2f}"] for _, v in g.sort_values(["group", "method"]).iterrows()],
                  text=("Method",)),
            table(["Neighbourhood group", "Method", "Squares flagged a month", "Among the busiest 41 that month",
                   "Among the busiest 41 over the year", "Flags that were right"],
                  [[group_name(v["group"]), v["method"], f"{v['per_month']:.1f}", f"{v['busiest_month']:.1f}",
                    f"{v['busiest_year']:.1f}", f"{100 * v['right']:.0f}%"]
                   for _, v in g.sort_values(["group", "method"]).iterrows()], text=("Method",)),
            "The second table was added after seeing the first, because one very busy square and one moderately busy "
            "square each count as one flag. It is not part of the protocol.",
            "Groups use national deciles from the English Indices of Deprivation 2025. Each square takes the "
            "neighbourhood of most of its incidents. An expected / recorded figure above 1 means the group was "
            "over-forecast.",
            fairness_text(r),
        ]
    out.append("Police data: data.police.uk. Deprivation data: Ministry of Housing, Communities and Local Government. "
               "Both contain public sector information licensed under the [Open Government Licence v3.0]"
               "(https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).")
    return "\n\n".join(out) + "\n"


def fairness_text(r):
    g = r["groups"][r["groups"]["method"] == r["verdict"]["use"]].set_index("group")
    poor, rich = g.iloc[0], g.iloc[-1]
    others = g.iloc[1:]
    other_right = (others["right"] * others["per_month"]).sum() / others["per_month"].sum()
    return (f"With the recommended method, the most deprived group holds {share(poor['flagged'])} of flagged squares but "
            f"{share(poor['recorded'])} of recorded incidents. About {poor['per_month']:.1f} of its squares are flagged "
            f"each month. Of the 41 squares that turned out busiest, {poor['busiest_month']:.1f} a month were in this "
            f"group, and {poor['busiest_year']:.0f} over the whole year. A flag there was right {100 * poor['right']:.0f}% "
            f"of the time, against {100 * other_right:.0f}% elsewhere. "
            + ("So poorer areas are flagged more often than a single month's incidents explain"
               if poor["per_month"] > poor["busiest_month"] else
               "So poorer areas are not flagged more often than a single month's incidents explain")
            + f". Expected incidents were {poor['ratio']:.2f} times the recorded number there, against "
            f"{rich['ratio']:.2f} in the least deprived group. This can't show whether recording itself is uneven, and "
            "the deprivation index partly uses police-recorded crime.")


def one_page(r):
    s, d = r["summary"], r["verdict"]
    a, m = s.loc[BENCHMARK], s.loc[MAIN]
    ahead = r["types"][r["types"]["enough"] & (r["types"]["use"] == MAIN)
                       & (r["types"]["model"] > r["types"]["benchmark"])]
    ahead = [f"{t['type'].lower()} ({points(t['model'] - t['benchmark'])} points)" for _, t in ahead.iterrows()]
    top = r["importance"].index[0].lower()
    out = [
        "# Model summary", NOTICE,
        "**What it does.** Ranks 812 squares, each 250 m wide, by the incidents expected in Durham City next month. It "
        "sees only a square, a month and past counts. It knows nothing about people.",
        "**How it was tested.** Gradient-boosted trees were trained on earlier months only and tested on "
        f"{d['months']} later months, {name(d['gaps'].index[0])} to {name(d['gaps'].index[-1])}.",
        f"**Result.** {verdict_text(r)}",
        table(["", "12-month average", "Machine learning model"], [
            ["Incidents caught in the top 5% of squares", share(a["mean"]), share(m["mean"])],
            ["Lowest and highest month", f"{share(a['low'])} to {share(a['high'])}", f"{share(m['low'])} to {share(m['high'])}"],
            ["Expected against recorded, all squares", f"{100 * (a['expected'] / a['recorded'] - 1):+.1f}%",
             f"{100 * (m['expected'] / m['recorded'] - 1):+.1f}%"]]),
        prototype_text(r),
        ("**Why it is close.** " if r["interval"][0] <= 0 <= r["interval"][1] else "**What it relies on.** ")
        + f"Crime clusters in the same squares from month to month. The model relies mostly on one "
        f"input, the {top}, which is " + ("the benchmark itself." if top == "last 12 months" else "simple too."),
    ]
    if ahead:
        out.append(f"**Leads worth testing.** The model was ahead for {', '.join(ahead)}. Several types were tested at "
                   "once, so this needs checking on new months.")
    if r["groups"] is not None:
        out.append(f"**Deprivation.** {fairness_text(r)}")
    out += [
        "**Limits**",
        f"- Only {len(r['months'])} months of data, so the first test month had "
        f"{len(r['months']) - d['months'] - LOOKBACK} months to train on.\n"
        "- Monthly data with approximate locations: no forecast by day, hour or address.\n"
        "- Recorded crime depends on what people report and how it is recorded.\n"
        "- Drugs and weapons offences are left out, because they partly reflect where police search.\n"
        "- British Transport Police records are not included.\n"
        "- Not independently reviewed, and not ready for operational use.",
        "**Use it for** prevention: lighting, design and support. **Do not use it** to judge, stop or search anyone.",
        "Full figures: [model_results.md](model_results.md). Rules set in advance: "
        "[protocol](../docs/phase2_protocol.md).",
    ]
    return "\n\n".join(out) + "\n"
