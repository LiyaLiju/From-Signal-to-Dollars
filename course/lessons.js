/* Teaching notes and checks for the seven project workstreams. */
window.LESSONS = [
  {
    id: "terminal",
    name: "Data terminal",
    title: "What happened to our $100?",
    intro:
      "The archive gives us a monthly return for each simulated company. Follow one investment through 2001 and see what those observations let us reconstruct.",
    lab: "Rebuild a return index",
    try: "Move from January to February. Predict the new balance before you move the slider.",
    notes: [
      [
        "Read the observation",
        "C0001’s January return was −8.96%. Start at 100 and multiply by 1 + r. Repeat on the new balance each month. The benchmark starts on the same date with the same 100.",
      ],
      [
        "What the terminal shows",
        "F2 Security opens one issuer. F3 Compare puts company and benchmark histories on a common baseline. Each point includes dividends. One monthly number leaves the opening price, intramonth high and low undetermined.",
      ],
    ],
    links: [
      ["Terminal guide", "terminal/README.md"],
      ["Company returns", "data/returns.csv"],
    ],
    quiz: [
      [
        "C0001 loses 8.96% in January and 6.11% in February. What is February’s starting balance?",
        ["100.00", "91.04", "84.93"],
        1,
        "January leaves 100 × (1 − 0.08957524) = 91.04. February’s change applies to that smaller balance.",
      ],
      [
        "Which chart can the supplied series support?",
        [
          "Monthly high and low candles",
          "A dividend-inclusive return index",
          "Intraday traded prices",
        ],
        1,
        "A total return determines the ratio of two index levels. Multiple intramonth price paths can produce that same return.",
      ],
    ],
  },
  {
    id: "pipeline",
    name: "Data pipeline & features",
    title: "When could we know the number?",
    intro:
      "A balance sheet has two dates. Step across a real filing and decide which balance belonged in the portfolio manager’s information set.",
    lab: "Move the decision date",
    try: "Compare January 31 with February 28. Which quarter can enter the February decision, and which month supplies its outcome?",
    notes: [
      [
        "Join on the publication date",
        "The December quarter of C0001 ended on December 31, 2000 and was published February 23, 2001. Until that release, September supplied the latest public assets. A late filing can fill an older gap in a trailing calculation.",
      ],
      [
        "Build one row per company and decision",
        "The panel has 116,083 company-months. A decision cross section contains 500 eligible benchmark members, or 84,000 eligible rows over 168 decisions. Twelve base features use exact calendar lags and screened accounting inputs. Cash flow yield requires four usable published quarters.",
      ],
      [
        "Keep the boundary physical",
        "The fixed research and backtest loaders filter string rows by information date before converting numbers. Pre-2001 history warms up the features. An exact company and next-month join retains final delisting returns.",
      ],
    ],
    links: [
      ["Panel definitions", "research_data/README.md"],
      ["Development loader", "signal_research/source.py"],
    ],
    quiz: [
      [
        "What asset balance could the January 31, 2001 decision use for C0001?",
        ["December’s $830.684m", "September’s $851.811m", "March’s $824.396m"],
        1,
        "The December balance was first published on February 23. September’s filed number was the latest available in January.",
      ],
      [
        "Which observation evaluates weights chosen on February 28?",
        [
          "February’s return",
          "The next fiscal quarter’s return",
          "March’s total return, including any delisting",
        ],
        2,
        "The decision is made after February has ended. The holding period is the next calendar month.",
      ],
    ],
  },
  {
    id: "signals",
    name: "Signals & alpha model",
    title: "Which signals earned a place?",
    intro:
      "Our proposal asked whether prices adjust slowly to news. Fourteen registered signals faced the same test. Compare the evidence for a change in forecast with the evidence for the forecast level.",
    lab: "Inspect the fourteen trials",
    try: "Compare forecast revisions with forward earnings yield. Then choose web traffic and check how many months support its estimate.",
    notes: [
      [
        "Rank first, measure second",
        "Within each month’s eligible benchmark, orient the scores and form two equal-weight tails. Subtract the bottom fifth’s next-month return from the top fifth’s. Drop whole tie groups crossing a boundary and require at least five actual names on each leg. The monthly Spearman IC separately measures agreement between score rank and return rank.",
      ],
      [
        "Judge consistency",
        "The spread t-statistic divides its monthly mean by a six-calendar-month Newey–West standard error. That allows nearby months to move together. The strict, signed t > 3 rule was fixed in advance. Sparse coverage shortens a signal’s record.",
      ],
      [
        "Convert three measurements into a forecast",
        "Clip each input at that month’s 2.5th and 97.5th percentiles, standardize across members, reverse asset growth and average the three contributions. Missing readings contribute zero. Rescale the composite to unit dispersion. Monthly alpha = 0.03 × trailing monthly volatility × score. The next lesson lets you inspect that calculation for actual holdings.",
      ],
    ],
    links: [
      ["All trial results", "signal_research/results/REPORT.md"],
      ["Inference protocol", "signal_research/PROTOCOL.md"],
      ["Alpha model", "checkpoint_alpha.py"],
    ],
    quiz: [
      [
        "Revisions had a positive 0.70% monthly spread and t = 2.15. What did the registered rule do?",
        ["Included the signal", "Reversed its sign", "Left it out"],
        2,
        "A positive estimate alone did not clear the strict t > 3 threshold. The original direction remained fixed.",
      ],
      [
        "What does a missing cash-flow reading contribute to the checkpoint composite?",
        [
          "Zero standardized contribution",
          "A zero-dollar cash flow before standardizing",
          "An extra half-weight for each other signal",
        ],
        0,
        "Neutralizing that standardized contribution leaves each of the three weights at one third.",
      ],
    ],
  },
  {
    id: "risk",
    name: "Risk & portfolio construction",
    title: "How much of a signal can we hold?",
    intro:
      "A forecast is a preference. A position spends real portfolio weight. Follow six names from the first rebalance and see where the optimizer put the money.",
    lab: "Trace a forecast into a holding",
    try: "Select C0147 to find a binding stock limit. Compare it with C0788, which has a larger portfolio weight and a negative active tilt.",
    notes: [
      [
        "Read an active weight",
        "Active weight = fund weight − benchmark weight. C0788 can be one of the largest positions and still be underweight. The three standardized contributions shown here come from the same 500-company cross section as the recorded trade.",
      ],
      [
        "Solve across the portfolio",
        "The long-only fund is fully invested. Each stock can deviate by two percentage points and each sector by five. Five principal components from 36 trailing months capture common risk. The optimizer caps predicted annual tracking error at 5% and trades off forecast return against one third of estimated trading cost.",
      ],
      [
        "Start from drifted holdings",
        "The ordinary member trade limit is 20% of one day’s average dollar volume. Forced exits and drift sometimes make that infeasible. The strategy minimizes the excess first. Eight development rebalances needed a relaxation. The engine bills full costs when measuring results.",
      ],
    ],
    links: [
      ["Portfolio rules", "checkpoint_risk/METHODS.md"],
      ["Strategy entry point", "strategy.py"],
      ["First-rebalance data", "checkpoint/results/holdings.csv.gz"],
    ],
    quiz: [
      [
        "A stock is 3.1% of the fund and 3.8% of its benchmark. Which exposure do we have?",
        [
          "An overweight of 3.1 pp",
          "An underweight of about 0.7 pp",
          "A short position",
        ],
        1,
        "Active weight is the difference between the two weights. A positive long position can be smaller than its benchmark position.",
      ],
      [
        "Why can realized tracking error exceed a 5% budget?",
        [
          "Costs are always 5%",
          "The optimizer can know future covariance",
          "The constraint uses an estimated covariance matrix",
        ],
        2,
        "The optimizer limits modeled dispersion at the decision date. Future realized returns and costs supply the measured volatility.",
      ],
    ],
  },
  {
    id: "backtest",
    name: "Backtesting & validation",
    title: "Where did the gross return go?",
    intro:
      "Read the fund ledger one holding month at a time. Follow gross active return through trading costs to the amount the fund actually kept.",
    lab: "Replay the monthly ledger",
    try: "Start at the first rebalance, then inspect the month with the highest cost or the worst net active return. Compare each with the full-period average.",
    notes: [
      [
        "Account for every dollar",
        "Apply target weights to next-month total returns. Subtract the benchmark to obtain gross active return, then subtract trading cost. The engine starts from benchmark holdings. It keeps a fixed $1bn for sizing and retains all 47 held delisting returns.",
      ],
      [
        "Annualize the same way as the engine",
        "Net active return per year is 12 × mean monthly net active return. Tracking error is √12 × the sample standard deviation of monthly net active returns. Their ratio was 0.77. The $42.7m figure is an annual arithmetic average on fixed capital.",
      ],
      [
        "Preserve the experiment",
        "We used 2001–2014 to select the signals and evaluate the portfolio. The 168 months measure development performance. The 2015–2020 validation run comes after freezing the specification.",
      ],
    ],
    links: [
      ["Audited monthly ledger", "checkpoint/results/monthly.csv"],
      ["Run summary", "checkpoint/results/summary.json"],
      ["Replay instructions", "checkpoint/README.md"],
    ],
    quiz: [
      [
        "Which equation reconciles the monthly ledger?",
        [
          "Gross fund return − cost − benchmark = net active",
          "Gross fund return + cost = net active",
          "Net active × benchmark = cost",
        ],
        0,
        "Gross fund return less the benchmark is gross active. Subtract the full engine cost to obtain net active.",
      ],
      [
        "What does $42.7m describe?",
        [
          "Final wealth after fourteen years",
          "A guaranteed annual profit",
          "Average annual net outperformance on fixed $1bn during development",
        ],
        2,
        "The engine multiplies the arithmetic monthly mean by twelve and by the fixed fund size.",
      ],
    ],
  },
  {
    id: "capacity",
    name: "Attribution & capacity",
    title: "What changes when the fund grows?",
    intro:
      "Two questions remain for the project. Where did active return come from, and how much would it cost to trade at a different size? Try one ledger decomposition and one order-sizing experiment.",
    lab: "Study contribution and trading size",
    try: "Change the example fund from $1bn to $4bn. Predict which part of the cost per dollar doubles. Switch to sectors to trace a real month.",
    notes: [
      [
        "A contribution you can reconcile",
        "For each held or benchmark name, multiply (fund weight − benchmark weight) by total return. The sector sums in this exercise add to the month’s gross active return. They combine all within-sector effects. A formal factor decomposition would estimate market, size, value and momentum exposures.",
      ],
      [
        "A capacity experiment for one trade",
        "The scenario holds a 0.5% order weight, $25m daily volume, 1.5% daily volatility, $10bn market cap and 2010 spread schedule fixed. The supplied cost model adds a half spread to impact proportional to the square root of participation. The working strategy’s ordinary limit is 20% of one day’s ADV.",
      ],
      [
        "What remains open",
        "The recorded checkpoint ran at $1bn. The sector arithmetic and hypothetical order are study exercises. Fund capacity would require the whole portfolio, execution constraints, turnover and costs at each size. Formal factor attribution and the full capacity sweep remain open.",
      ],
    ],
    links: [
      ["Supplied cost model", "data/cost_model.py"],
      ["Holdings ledger", "checkpoint/results/holdings.csv.gz"],
      ["Remaining research", "checkpoint/BRIEFING.md"],
    ],
    quiz: [
      [
        "If trade dollars quadruple while ADV and volatility are fixed, what happens to impact per dollar below the cap?",
        ["It is unchanged", "It doubles", "It quadruples"],
        1,
        "The model uses the square root of trade dollars divided by ADV. The square root of four is two.",
      ],
      [
        "Can this one-stock example establish the fund’s maximum capacity?",
        [
          "Yes, extrapolate its cost to every holding",
          "Yes, use annual return divided by trade size",
          "No, the portfolio and its trades must be evaluated together",
        ],
        2,
        "Liquidity, spreads, position changes and constraints differ by name and by month.",
      ],
    ],
  },
  {
    id: "briefing",
    name: "Report & presentation",
    title: "Which claims can we defend?",
    intro:
      "Turn the checkpoint into a five-minute explanation. Choose a claim, inspect its evidence, and practice saying where the evidence ends.",
    lab: "Rehearse the checkpoint",
    try: "Try giving each part aloud before revealing the speaker note. Include the sample period and the difference between predicted and realized risk.",
    notes: [
      [
        "Lead with the experiment",
        "A simulated long-only $1bn portfolio used three of fourteen registered signals. It earned 4.27% annualized net active return in the development sample. The checkpoint reconciles that headline to gross return, trading cost and benchmark.",
      ],
      [
        "Explain what surprised us",
        "Forecast yield passed while forecast revisions missed. The result offers stronger evidence for valuation than for delayed response to forecast news. Realized net tracking error of 5.54% exceeded the mean prediction of 4.46%.",
      ],
      [
        "Close with an honest next step",
        "Investigate factor exposures, capacity and liquidity exceptions. Freeze the development choices before using 2015–2020 once. The course and checkpoint stop at the development evidence. The instructor’s 2021–2025 period remains sealed.",
      ],
    ],
    links: [
      ["Five-minute briefing", "checkpoint/BRIEFING.md"],
      ["Performance evidence", "checkpoint/results/summary.json"],
      ["Research evidence", "signal_research/results/REPORT.md"],
    ],
    quiz: [
      [
        "Which headline can the team defend today?",
        [
          "The strategy proved 4.27% out of sample",
          "The strategy averaged 4.27% net active per year on 2001–2014 development data",
          "The strategy will earn $42.7m next year",
        ],
        1,
        "The years in the result also determined signal selection. State the period and the development status with the number.",
      ],
      [
        "What directly tests the proposal’s forecast-news hypothesis?",
        [
          "The forecast level alone",
          "Only the portfolio’s net information ratio",
          "The change in forecasts, whose t-statistic was 2.15",
        ],
        2,
        "Forward earnings yield mixes forecast level and valuation. Revisions directly measure forecast changes and missed the screen.",
      ],
    ],
  },
];
