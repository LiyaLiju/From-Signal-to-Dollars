/* Data are numeric snapshots exported from the fixed development run. */
(() => {
  const d = window.COURSE_DATA;
  const labels = [
    "Forecast revisions",
    "Forward earnings yield",
    "Change in analyst count",
    "Web traffic growth",
    "Seasonal earnings change",
    "Book-to-market",
    "Cash flow yield",
    "Accruals to assets",
    "Asset growth",
    "Momentum",
    "One-month reversal",
    "Volatility",
    "Residual momentum",
    "Failure safety",
  ];
  const sea = "#72dfc6",
    sand = "#f4c77c",
    rose = "#f3a59d",
    grid = "#385555";
  const fmt = (x, n = 2) => Number(x).toFixed(n).replace(/^-/, "−");
  const pct = (x, n = 2) => fmt(100 * x, n) + "%";
  const pp = (x) => fmt(100 * x, 2) + " pp";
  const usd = (x) =>
    "$" + Number(x).toLocaleString("en-US", { maximumFractionDigits: 0 });
  const month = (s) =>
    new Date(s + "T12:00:00Z").toLocaleDateString("en-US", {
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  const day = (s) =>
    new Date(s + "T12:00:00Z").toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    });
  const el = (id) => document.getElementById(id);
  const chart = () => el("figure");
  const controls = () => el("lab-controls");
  const stat = (name, value, color = "") =>
    '<div class="stat"><small>' +
    name +
    '</small><b class="' +
    color +
    '">' +
    value +
    "</b></div>";
  const stats = (...items) => '<div class="stats">' + items.join("") + "</div>";
  const header = (over, title, right = "") =>
    '<div class="stage-head"><div><div class="lab-over">' +
    over +
    '</div><div class="stage-title">' +
    title +
    "</div></div>" +
    right +
    "</div>";
  const copy = (s) => '<p class="stage-copy">' + s + "</p>";
  const bar = (name, value, fraction, color = "") =>
    '<div class="bar-row"><span>' +
    name +
    '</span><span class="bar-track"><i class="' +
    color +
    '" style="width:' +
    Math.max(0, Math.min(100, fraction * 100)) +
    '%"></i></span><span>' +
    value +
    "</span></div>";
  const slider = (title, max, current) =>
    '<label class="control">' +
    title +
    ' <input id="range" type="range" min="0" max="' +
    max +
    '" value="' +
    current +
    '"><output for="range" id="value"></output></label>';
  function select(title, entries, selected) {
    return (
      '<label class="control">' +
      title +
      ' <select id="choose">' +
      entries
        .map(
          (s, i) =>
            '<option value="' +
            i +
            '" ' +
            (selected === i ? "selected" : "") +
            ">" +
            s +
            "</option>",
        )
        .join("") +
      "</select></label>"
    );
  }
  function switches(titles, active) {
    return (
      '<div class="switch" role="group" aria-label="Exercise view">' +
      titles
        .map(
          (v, i) =>
            '<button type="button" data-mode="' +
            i +
            '" aria-pressed="' +
            (i === active) +
            '">' +
            v +
            "</button>",
        )
        .join("") +
      "</div>"
    );
  }
  function bindRange(draw, format) {
    const range = el("range");
    function change() {
      const i = +range.value;
      el("value").textContent = format(i);
      range.setAttribute("aria-valuetext", format(i));
      draw(i);
    }
    range.oninput = change;
    change();
    return (i) => {
      range.value = i;
      change();
    };
  }
  function bindSelect(draw) {
    const input = el("choose");
    input.onchange = () => draw(+input.value);
    draw(+input.value);
  }
  function bindModes(fn) {
    controls()
      .querySelectorAll("[data-mode]")
      .forEach((b) => (b.onclick = () => fn(+b.dataset.mode)));
  }
  function attrWidth() {
    const box = chart();
    return Math.max(
      230,
      Math.floor(
        box.clientWidth - parseFloat(getComputedStyle(box).paddingLeft) * 2,
      ),
    );
  }
  const text = (x, y, s, align = "middle") =>
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    align +
    '">' +
    s +
    "</text>";
  const line = (x, y, X, Y, c = grid, extra = "") =>
    '<line x1="' +
    x +
    '" y1="' +
    y +
    '" x2="' +
    X +
    '" y2="' +
    Y +
    '" stroke="' +
    c +
    '" ' +
    extra +
    " />";
  const circle = (x, y, r, c) =>
    '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + c + '"/>';
  function svg(W, H, marks, description) {
    return (
      '<svg class="plot" viewBox="0 0 ' +
      W +
      " " +
      H +
      '" role="img" aria-label="' +
      description +
      '">' +
      marks +
      "</svg>"
    );
  }
  function curve(values, x, y, color) {
    const points = values
      .map((v, i) => (i ? "L" : "M") + x(i).toFixed(2) + "," + y(v).toFixed(2))
      .join(" ");
    return (
      '<path d="' +
      points +
      '" fill="none" stroke="' +
      color +
      '" stroke-width="2.7" stroke-linejoin="round" stroke-linecap="round"/>'
    );
  }
  const indices = (key) =>
    d.returns.reduce((list, r) => [...list, list.at(-1) * (1 + r[key])], [100]);
  const companies = indices("ret"),
    bench = indices("bench_ret");
  function terminal() {
    controls().innerHTML = slider("Hold through", 12, 12);
    bindRange(
      (i) => {
        const W = attrWidth(),
          H = 185,
          left = 36,
          right = W - 12,
          top = 12,
          bottom = H - 25;
        const x = (j) => left + (j * (right - left)) / 12,
          y = (v) => bottom - ((v - 40) * (bottom - top)) / 110;
        let marks = "";
        [50, 75, 100, 125, 150].forEach((v) => {
          marks +=
            line(left, y(v), right, y(v)) + text(left - 6, y(v) + 4, v, "end");
        });
        [
          [0, "Dec ’00"],
          [3, "Mar"],
          [6, "Jun"],
          [9, "Sep"],
          [12, "Dec ’01"],
        ].forEach(
          ([j, s]) =>
            (marks += text(
              x(j),
              H - 3,
              s,
              j === 0 ? "start" : j === 12 ? "end" : "middle",
            )),
        );
        marks += line(
          x(i),
          top,
          x(i),
          bottom,
          "#81998e",
          'stroke-dasharray="3 4"',
        );
        for (const [series, color] of [
          [bench, sand],
          [companies, sea],
        ]) {
          marks +=
            curve(series.slice(0, i + 1), x, y, color) +
            circle(x(i), y(series[i]), 4, color);
        }
        chart().innerHTML =
          header(
            "Simulated company · 2001",
            "Growth of 100",
            '<div class="legend"><span><i></i>C0001</span><span><i class="gold"></i>Benchmark</span></div>',
          ) +
          svg(
            W,
            H,
            marks,
            "Company and benchmark total-return indices through the chosen month",
          ) +
          stats(
            stat("Company index", fmt(companies[i]), "sea"),
            stat("Benchmark index", fmt(bench[i]), "gold"),
            stat(
              "Company monthly return",
              i ? pct(d.returns[i - 1].ret) : "Baseline",
            ),
          );
      },
      (i) => (i ? month(d.returns[i - 1].month) : "Dec 2000"),
    );
  }

  function pipeline() {
    const dates = [
      "2000-12-31",
      "2001-01-31",
      "2001-02-28",
      "2001-03-31",
      "2001-04-30",
      "2001-05-31",
    ];
    const holdings = [
      "Jan 2001",
      "Feb 2001",
      "Mar 2001",
      "Apr 2001",
      "May 2001",
      "Jun 2001",
    ];
    controls().innerHTML = slider("Decision", 5, 1);
    bindRange(
      (i) => {
        const date = dates[i],
          latest = d.filings.filter((f) => f.report_date <= date).at(-1);
        const rail = d.filings
          .map((f) => {
            const known = f.report_date <= date,
              ended = f.fiscal_period_end <= date;
            return (
              '<div class="' +
              (known ? "published" : "") +
              '"><small>Quarter ended</small><strong>' +
              month(f.fiscal_period_end) +
              "</strong><small>" +
              (known
                ? "Filed " + day(f.report_date)
                : ended
                  ? "Awaiting filing"
                  : "Future quarter") +
              "</small></div>"
            );
          })
          .join("");
        chart().innerHTML =
          header(
            "C0001 · accounting availability",
            "Information at " + day(date),
          ) +
          '<div class="rail">' +
          rail +
          "</div>" +
          stats(
            stat(
              "Latest usable assets",
              "$" + fmt(latest.total_assets, 3) + "m",
              "sea",
            ),
            stat("Public since", day(latest.report_date)),
            stat("Holding month", holdings[i], "gold"),
          );
      },
      (i) => day(dates[i]),
    );
  }

  function signals() {
    controls().innerHTML = select("Candidate", labels, 8);
    bindSelect((i) => {
      const r = d.signals[i],
        W = attrWidth(),
        H = 78,
        L = 14,
        R = W - 15;
      const x = (t) => L + ((t + 1) * (R - L)) / 6.5;
      let marks = line(L, 43, R, 43);
      [-1, 0, 1, 2, 3, 4, 5].forEach((t) => (marks += text(x(t), 68, t)));
      marks +=
        line(x(3), 7, x(3), 49, sand, 'stroke-dasharray="3 3"') +
        text(x(3), 11, "t > 3");
      d.signals.forEach((s, j) => {
        if (j !== i)
          marks += circle(
            x(s.spread_hac_t),
            43,
            3.25,
            s.passes_spread_t_gt_3 ? sea : "#91a69c",
          );
      });
      marks +=
        circle(x(r.spread_hac_t), 43, 7, sand) +
        circle(x(r.spread_hac_t), 43, 3, "#162e2f");
      chart().innerHTML =
        header(
          "Registered trial " + r.trial + " · 2001–2014",
          labels[i],
          '<span class="verdict ' +
            (r.passes_spread_t_gt_3 ? "pass" : "") +
            '">' +
            (r.passes_spread_t_gt_3 ? "Passed screen" : "Below cutoff") +
            "</span>",
        ) +
        copy(
          r.definition +
            " " +
            (r.direction === -1
              ? "Lower raw values were preferred."
              : "Higher values were preferred."),
        ) +
        svg(
          W,
          H,
          marks,
          "All fourteen signed spread t-statistics on one scale. Selected candidate " +
            fmt(r.spread_hac_t),
        ) +
        stats(
          stat("Spread t-statistic", fmt(r.spread_hac_t), "gold"),
          stat("Monthly spread", pct(r.spread_mean)),
          stat("Spread months", r.spread_months + " / 168"),
          stat("Mean rank IC", fmt(r.ic_mean, 3)),
        ) +
        copy(
          "Scored " +
            pct(r.coverage, 1) +
            " of eligible company-months. The 95% HAC interval for the mean monthly spread is " +
            pct(r.spread_ci95_low) +
            " to " +
            pct(r.spread_ci95_high) +
            ".",
        );
    });
  }

  function risk() {
    controls().innerHTML = select(
      "Company",
      d.names.map((n) => n.company_id),
      4,
    );
    bindSelect((i) => {
      const r = d.names[i],
        a = r.weight - r.benchmark_weight;
      chart().innerHTML =
        header(
          "First rebalance · 31 Dec 2000",
          r.company_id + " · forecast to weight",
        ) +
        '<div class="weight-rows">' +
        bar(
          "Benchmark",
          pct(r.benchmark_weight),
          r.benchmark_weight / 0.06,
          "alt",
        ) +
        bar("Fund target", pct(r.weight), r.weight / 0.06) +
        "</div>" +
        stats(
          stat("Active weight", pp(a), "sea"),
          stat("Monthly alpha", pct(r.alpha, 3)),
          stat("Composite score", fmt(r.score)),
          stat("Monthly volatility", pct(r.volatility)),
        ) +
        copy(
          "Oriented z-scores &nbsp;·&nbsp; Asset growth <strong>" +
            fmt(r.z_asset_growth_yoy) +
            "</strong> &nbsp;·&nbsp; Cash flow <strong>" +
            fmt(r.z_cash_flow_yield) +
            "</strong> &nbsp;·&nbsp; Forward yield <strong>" +
            fmt(r.z_forward_earnings_yield) +
            "</strong>. After averaging and rescaling, 0.03 × " +
            pct(r.volatility) +
            " × " +
            fmt(r.score) +
            " gives " +
            pct(r.alpha, 3) +
            " expected active return for January.",
        );
    });
  }

  function backtest() {
    controls().innerHTML =
      slider("Holding month", 167, 0) +
      '<div class="switch"><button id="highest">Highest cost</button><button id="worst">Worst net month</button></div>';
    const jump = bindRange(
      (i) => {
        const r = d.months[i],
          W = attrWidth(),
          H = 128,
          L = 35,
          R = W - 10,
          T = 12,
          B = H - 20;
        const max =
          Math.max(...d.months.map((m) => Math.abs(m.active_net))) * 1.12;
        const x = (j) => L + (j * (R - L)) / 167,
          y = (v) => (B + T) / 2 - (v * (B - T)) / (2 * max);
        let marks = "";
        [-0.1, 0, 0.1]
          .filter((v) => Math.abs(v) < max)
          .forEach(
            (v) =>
              (marks +=
                line(L, y(v), R, y(v)) +
                text(L - 5, y(v) + 3, fmt(100 * v, 0) + "%", "end")),
          );
        marks +=
          curve(
            d.months.map((m) => m.active_net),
            x,
            y,
            "#8aa79e",
          ) +
          line(x(i), T, x(i), B, sand) +
          circle(x(i), y(r.active_net), 4.6, sea) +
          text(L, H - 1, "2001", "start") +
          text(R, H - 1, "2014", "end");
        chart().innerHTML =
          header("Audited $1bn ledger · net active history", month(r.month)) +
          svg(
            W,
            H,
            marks,
            "Monthly net active return across the development sample. Marker identifies selected holding month.",
          ) +
          stats(
            stat("Gross active", pct(r.active_gross), "sea"),
            stat("Trading cost", pct(r.cost), "gold"),
            stat("Net active", pct(r.active_net), "sea"),
            stat("Net active dollars", usd(r.active_net * d.summary.aum_usd)),
          ) +
          copy(
            "Weights chosen " +
              day(r.rebalance_date) +
              ". The fund held " +
              r.n_holdings +
              " positions. Held delistings this month: " +
              r.held_delistings +
              ". Full-period annual averages: 4.96% gross − 0.69% cost = 4.27% net (rounded).",
          );
      },
      (i) => month(d.months[i].month),
    );
    function extremum(key, dir) {
      return d.months.reduce(
        (best, m, i) => (dir * (m[key] - d.months[best][key]) > 0 ? i : best),
        0,
      );
    }
    el("highest").onclick = () => jump(extremum("cost", 1));
    el("worst").onclick = () => jump(extremum("active_net", -1));
  }

  function capacity() {
    function view(mode) {
      controls().innerHTML =
        switches(["Order size", "Sector contribution"], mode) +
        (mode ? slider("Holding month", 167, 0) : slider("Fund size", 15, 3));
      bindModes(view);
      if (mode) {
        bindRange(
          (i) => {
            const r = d.sectors[i],
              rows = Object.entries(r)
                .filter(([k]) => k !== "month")
                .sort((a, b) => b[1] - a[1]);
            chart().innerHTML =
              header(
                "Holdings arithmetic · gross active return",
                month(r.month),
              ) +
              '<table class="cost-table"><thead><tr><th>Sector</th><th>Contribution</th></tr></thead><tbody>' +
              rows
                .map(
                  ([s, v]) =>
                    "<tr><td>" +
                    s +
                    '</td><td class="' +
                    (v < 0 ? "rose" : "sea") +
                    '">' +
                    pp(v) +
                    "</td></tr>",
                )
                .join("") +
              "</tbody></table>" +
              stats(
                stat(
                  "Sector sum",
                  pp(rows.reduce((sum, [, v]) => sum + v, 0)),
                  "sea",
                ),
                stat("Ledger gross active", pct(d.months[i].active_gross)),
              ) +
              copy(
                "Each contribution sums active weight × next-month total return. Contributions use percentage points of total fund value.",
              );
          },
          (i) => month(d.months[i].month),
        );
      } else {
        bindRange(
          (i) => {
            const r = d.costs[i];
            chart().innerHTML =
              header(
                "Illustrative single order · 2010 cost schedule",
                "Trading 0.5% of a $" + fmt(r.aum, 2) + "bn fund",
              ) +
              '<div class="weight-rows">' +
              bar(
                "Half spread",
                fmt(r.spread, 1) + " bp",
                r.spread / 100,
                "alt",
              ) +
              bar("Market impact", fmt(r.impact, 1) + " bp", r.impact / 100) +
              "</div>" +
              stats(
                stat("Order size", "$" + fmt(r.trade_m, 2) + "m"),
                stat("Share of daily volume", pct(r.participation, 0), "gold"),
                stat("Cost per dollar", fmt(r.cost, 1) + " bp"),
                stat("Order cost", usd(r.dollars), "sea"),
              ) +
              copy(
                "1 basis point (bp) is 0.01%. " +
                  (r.participation > 0.20000001
                    ? "This illustrative order exceeds the strategy’s ordinary 20% daily volume limit."
                    : r.participation >= 0.19999999
                      ? "This order reaches the strategy’s ordinary 20% daily volume limit."
                      : "This order fits the strategy’s ordinary 20% daily volume limit.") +
                  " Each order uses $25m ADV and 1.5% daily volatility.",
              );
          },
          (i) => "$" + fmt(d.costs[i].aum, 2) + "bn",
        );
      }
    }
    view(0);
  }

  const cards = [
    [
      "0:00–0:40",
      "What ran?",
      "168 monthly rebalances",
      "A simulated, fully invested $1bn long-only fund traded from January 2001 to December 2014. Signal selection and evaluation shared the development period.",
    ],
    [
      "0:40–1:40",
      "What survived the screen?",
      "3 of 14 signals",
      "Lower asset growth, higher cash flow yield and higher forward earnings yield passed. Revisions reached t = 2.15, so the evidence for delayed forecast news was weaker.",
    ],
    [
      "1:40–2:50",
      "How did we invest?",
      "5% predicted TE budget",
      "Combine three standardized signals and convert the score to monthly alpha. The optimizer weighs expected return, common risk, execution cost, stock limits, sector limits and liquidity.",
    ],
    [
      "2:50–4:15",
      "What reached the fund?",
      "$42.7m net per year",
      "On fixed $1bn, $49.6m gross less $6.9m trading costs left $42.7m annual average. Realized net TE was 5.54%, compared with mean predicted TE of 4.46%.",
    ],
    [
      "4:15–5:00",
      "What is still open?",
      "One reserved validation run",
      "Study the risk gap, factor attribution, liquidity exceptions and capacity on development data. Freeze the decisions before opening 2015–2020. The instructor holds 2021–2025.",
    ],
  ];
  function briefing() {
    controls().innerHTML = select(
      "Briefing section",
      cards.map((c) => c[0] + " · " + c[1]),
      0,
    );
    bindSelect((i) => {
      const [time, prompt, evidence, note] = cards[i];
      chart().innerHTML =
        header("Five-minute checkpoint · " + time, prompt) +
        '<p class="evidence">' +
        evidence +
        '</p><p class="claim">Explain the evidence in one or two sentences.</p>' +
        '<button class="dark-button" id="reveal" aria-expanded="false" aria-controls="speaker">Reveal speaker note</button><p class="note-reveal" id="speaker" hidden>' +
        note +
        "</p>";
      el("reveal").onclick = () => {
        const closed = el("speaker").hidden;
        el("speaker").hidden = !closed;
        el("reveal").setAttribute("aria-expanded", closed);
        el("reveal").textContent = closed
          ? "Hide speaker note"
          : "Reveal speaker note";
      };
    });
  }
  window.COURSE_LABS = {
    terminal,
    pipeline,
    signals,
    risk,
    backtest,
    capacity,
    briefing,
  };
})();
