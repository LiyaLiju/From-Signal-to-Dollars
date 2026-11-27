"""Format the same short development report from each replay's unrounded metrics."""

import pandas as pd


def fmt(value, spec):
    return format(value, spec) if pd.notna(value) else "—"


def render(summary, monthly):
    selected = summary.loc[summary.passes_spread_t_gt_3].sort_values("spread_hac_t", ascending=False)
    months = monthly.drop_duplicates("holding_month")
    lines = [
        "# Proposal signal research, January 2001–December 2014",
        "",
        f"The 14 registered candidates were evaluated across {len(months)} monthly decisions "
        f"and {months.eligible.sum():,} eligible benchmark company-months. "
        f"Next-month outcomes include {months.eligible_delistings.sum()} final delisting returns. "
        "Each score is oriented so that higher means preferred.",
        "",
        f"**{len(selected)} of 14 candidates passed the prespecified gross spread HAC t > 3 screen.**",
    ]
    if len(selected):
        lines.append("Passing candidates in descending order of spread t were " +
                     ", ".join(f"`{r.signal}` ({r.spread_hac_t:.2f})" for r in selected.itertuples()) + ".")
    lines.extend([
        "",
        "| Candidate | Scored / eligible | IC months | Mean IC | Spread months | Monthly top − bottom | 95% HAC interval | Spread t | Pass |",
        "|---|---:|---:|---:|---:|---:|---:|---:|:---:|",
    ])
    for r in summary.itertuples():
        interval = (f"{r.spread_ci95_low:.2%} to {r.spread_ci95_high:.2%}"
                    if pd.notna(r.spread_ci95_low) else "—")
        lines.append(f"| `{r.signal}` | {r.coverage:.1%} | {r.ic_months} | {fmt(r.ic_mean, '.3f')} | "
                     f"{r.spread_months} | {fmt(r.spread_mean, '.2%')} | {interval} | "
                     f"{fmt(r.spread_hac_t, '.2f')} | {'Yes' if r.passes_spread_t_gt_3 else 'No'} |")
    s = summary.set_index("signal")
    traffic = s.loc["traffic_growth_yoy"]
    analyst = monthly[(monthly.signal == "analyst_change_1m") & monthly.spread.notna()]
    safety = s.loc["failure_safety"]
    lines.extend(["", "## Reading the results", ""])
    yield_row = s.loc["forward_earnings_yield"]
    revision = s.loc["forecast_revision_1m"]
    lines.append(f"* The proposal's forward earnings yield had a {yield_row.spread_mean:.2%} monthly spread "
                 f"(t = {yield_row.spread_hac_t:.2f}). Upward one-month forecast revisions had "
                 f"a {revision.spread_mean:.2%} spread (t = {revision.spread_hac_t:.2f}). "
                 "Yield measures the forecast level relative to price; revisions measure changes in forecasts. "
                 "Evidence for the level alone cannot establish a delayed response to new information.")
    if traffic.spread_months:
        lines.append(f"* Traffic growth has {traffic.spread_months} evaluable holding months "
                     f"({traffic.first_spread_month:%b %Y}–{traffic.last_spread_month:%b %Y}), "
                     f"with {traffic.coverage_on_spread_months:.1%} coverage during those months. "
                     "Its estimate describes the covered subset over a shorter period.")
    if len(analyst):
        lines.append(f"* Analyst coverage changes are discrete. After excluding boundary ties, "
                     f"the median realized analyst-change legs have {analyst.top_n.median():g} top names "
                     f"and {analyst.bottom_n.median():g} bottom names versus a target of "
                     f"{analyst.target_per_tail.median():g} each on measurable months. "
                     f"Only {len(analyst)} of {len(months)} months support both legs under the tie rule.")
    lines.append(f"* The failure-safety spread is measurable in {safety.spread_months} months "
                 f"with {fmt(safety.coverage_on_spread_months, '.1%')} coverage in those months. "
                 "The expanding failure model requires at least five matured failure events before its first fit.")
    lines.extend([
        "",
        "The spread is the gross return to one equally weighted top leg less one equally weighted bottom leg. "
        "Its relevance to a $1bn long-only fund depends on benchmark weights, feasible active positions, "
        "trading costs and capacity. These are development estimates. The interval on each row describes "
        "uncertainty for that single candidate; the shared sample and related signals matter when reading all 14.",
        "",
        "The [protocol](../PROTOCOL.md) specifies directions, eligibility, tie handling, minimum samples "
        "and six-calendar-month Bartlett inference. The [trial register](../trials.csv) records all attempts. "
        "The [monthly file](monthly.csv) includes coverage, delisting counts, tail counts, leg returns "
        "and reasons for missing statistics. The [summary](summary.csv) also contains IC inference, "
        "unrounded screening decisions and arithmetic annualized spreads.",
    ])
    return "\n".join(lines) + "\n"
