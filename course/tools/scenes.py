"""Original project scenes for 3b1b/manim. Render via render.py."""

import json
import os
from pathlib import Path

import numpy as np
from manimlib import (
    Scene,
    VGroup,
    VMobject,
    Text,
    Dot,
    Line,
    FadeIn,
    FadeOut,
    ShowCreation,
    LaggedStart,
    MoveToTarget,
)

COURSE = Path(__file__).resolve().parents[1]
DATA = json.loads(
    (COURSE / "assets/data.js").read_text().split(" = ", 1)[1].rstrip(";\n")
)
STORY = json.loads((COURSE / "tools/story.json").read_text())
INK, DIM, TEAL, GOLD, ROSE, GRID = (
    "#F6F0DF",
    "#BED0CA",
    "#62DBC1",
    "#F6C273",
    "#E79B97",
    "#3A5556",
)


def pt(x, y):
    return np.array([x, y, 0.0])


def words(s, x, y, size=33, color=INK, font="Helvetica Neue"):
    return Text(
        s, font=font, font_size=size, fill_color=color, base_color=color
    ).move_to(pt(x, y))


def line(x1, y1, x2, y2, color=GRID, width=3):
    return Line(pt(x1, y1), pt(x2, y2), stroke_color=color, stroke_width=width)


def path(points, color, width=5):
    return VMobject(stroke_color=color, stroke_width=width).set_points_as_corners(
        points
    )


def bars(rows, scale, suffix, left=0, digits=2, value_column=None):
    """Horizontal bars share a zero point and one scale."""
    g = VGroup()
    for i, (label, val, color) in enumerate(rows):
        y = 1.25 - i * 0.96
        g.add(words(label, -4.05, y, 29))
        start = -1.65 + left
        end = start + scale * val
        g.add(line(start, y, end, y, color, 20))
        g.add(
            words(
                f"{val:.{digits}f}{suffix}",
                value_column
                if value_column is not None
                else end + (0.78 if val >= 0 else -0.70),
                y,
                29,
                color,
            )
        )
    return g


def flow(nodes):
    g = VGroup()
    gap = 4.15
    for i, (tag, value, color) in enumerate(nodes):
        x = (i - 1) * gap
        if i:
            g.add(line(x - gap + 0.18, 0.50, x - 0.18, 0.50))
        g.add(
            Dot(pt(x, 0.5), radius=0.13, fill_color=color),
            words(tag, x, 1.34, 29, DIM),
            words(value, x, -0.34, 36, color),
        )
    return g


def return_path(stage):
    rows = DATA["returns"]

    def curve(key):
        return np.r_[100.0, 100 * np.cumprod([1 + r[key] for r in rows])]

    company, bench = curve("ret"), curve("bench_ret")
    low, high = 0, 200

    def pos(i, val):
        return pt(-4.8 + 9.5 * i / 12, -1.75 + 3.5 * (val - low) / (high - low))

    g = VGroup()
    for tick in (0, 50, 100, 150, 200):
        y = pos(0, tick)[1]
        g.add(line(-4.8, y, 4.8, y), words(str(tick), -5.42, y, 23, DIM))
    for i, label in [(0, "Dec 2000"), (6, "Jun"), (12, "Dec 2001")]:
        g.add(words(label, pos(i, 0)[0], -2.13, 25, DIM))
    end = [1, 2, 12][stage]
    for series, color in [(company, TEAL)] + ([(bench, GOLD)] if stage == 2 else []):
        points = [pos(i, series[i]) for i in range(end + 1)]
        g.add(path(points, color), Dot(points[-1], radius=0.10, fill_color=color))
    if stage == 2:
        g.add(
            words("C0001", 2.5, 2.15, 26, TEAL), words("Benchmark", 4.3, 2.15, 26, GOLD)
        )
    else:
        g.add(words(f"C0001  ·  {company[end]:.2f}", 2.9, 2.1, 30, TEAL))
    return g


def dates(stage):
    steps = [
        ("Period end", "31 Dec", GOLD),
        ("Report arrives", "23 Feb", GOLD),
        ("Decision", "28 Feb", TEAL),
    ]
    focus = [
        (0, "Latest public assets   $851.811m"),
        (1, "December assets published   $830.684m"),
        (2, "February weights earn March returns"),
    ][stage]
    g = flow(steps)
    g.add(words(focus[1], 0, -1.47, 38, TEAL))
    x = (focus[0] - 1) * 4.15
    g.add(line(x - 0.82, -0.84, x + 0.82, -0.84, TEAL))
    return g


def ranks(stage):
    if stage == 0:
        g = VGroup()
        for i in range(25):
            color = ROSE if i < 5 else TEAL if i >= 20 else DIM
            g.add(Dot(pt(-5.25 + i * 0.44, 0.37), radius=0.098, fill_color=color))
        g.add(
            words("Bottom fifth", -4.35, -0.49, 27, ROSE),
            words("Top fifth", 4.35, -0.49, 27, TEAL),
            words("25 illustrative ranked names", 0, 1.5, 32),
            words("Spread = mean top return − mean bottom return", 0, -1.54, 34),
        )
        return g
    if stage == 1:
        rows = [
            ("Asset growth", 4.90, TEAL),
            ("Cash flow yield", 4.63, TEAL),
            ("Forward yield", 3.39, TEAL),
            ("Revisions", 2.15, GOLD),
        ]
        g = bars(rows, 1.08, "", value_column=4.9)
        x = -1.65 + 3 * 1.08
        g.add(line(x, -2.1, x, 1.72, GOLD, 3), words("t = 3", x, 2.03, 24, GOLD))
        return g
    return flow(
        [
            ("Oriented inputs", "−g, +c, +e", TEAL),
            ("Equal weights", "⅓ each", GOLD),
            ("Forecast", "0.03 × σ × score", TEAL),
        ]
    )


def risk(stage):
    row = next(r for r in DATA["names"] if r["company_id"] == "C0147")
    if stage < 2:
        b = row["benchmark_weight"] * 100
        g = bars(
            [("Benchmark", b, GOLD), ("Target", row["weight"] * 100, TEAL)][
                : stage + 1
            ],
            2.34,
            "%",
        )
        x = -1.65 + 2.34 * (b + 2)
        g.add(
            line(x, -0.7, x, 1.85, ROSE, 3),
            words("Stock ceiling", x, 2.15, 25, ROSE),
            words("C0147  ·  December 2000 decision", 0, -1.52, 32, DIM),
        )
        return g
    return flow(
        [
            ("Stock tilt", "±2 pp", TEAL),
            ("Sector tilt", "±5 pp", GOLD),
            ("Risk budget", "5% a year", TEAL),
        ]
    )


def fund(stage):
    if stage == 0:
        return flow(
            [
                ("Dec 31", "Set weights", GOLD),
                ("January", "Earn returns", TEAL),
                ("Jan 31", "Drift & repeat", GOLD),
            ]
        )
    if stage == 1:
        r = DATA["months"][0]
        return bars(
            [
                ("Gross active", 100 * r["active_gross"], TEAL),
                ("Trading cost", 100 * r["cost"], GOLD),
                ("Net active", 100 * r["active_net"], TEAL),
            ],
            1.70,
            "%",
        )
    s = DATA["summary"]
    return bars(
        [
            ("Gross active", s["gross_active_usd_pa"] / 1e6, TEAL),
            ("Trading cost", s["cost_usd_pa"] / 1e6, GOLD),
            ("Net active", s["net_active_usd_pa"] / 1e6, TEAL),
        ],
        0.115,
        "m",
        digits=1,
    )


def capacity(stage):
    if stage == 0:
        r = DATA["sectors"][0]
        return bars(
            [
                (label, r[k] * 100, TEAL if r[k] > 0 else ROSE)
                for k, label in (
                    ("Financials", "Financials"),
                    ("Energy", "Energy"),
                    ("Information Technology", "Technology"),
                )
            ],
            2.6,
            " pp",
            left=2,
        )
    if stage == 1:
        return flow(
            [
                ("Portfolio weight", "0.5%", TEAL),
                ("Trade at $1bn", "$5m", GOLD),
                ("Trade at $4bn", "$20m", GOLD),
            ]
        )
    g = VGroup()
    p = [pt(-4 + 8 * r["aum"] / 4, -1.5 + 3 * r["impact"] / 85) for r in DATA["costs"]]
    g.add(line(-4, -1.5, 4.6, -1.5), line(-4, -1.5, -4, 1.8), path(p, TEAL))
    for i, label in [(3, "$1bn"), (15, "$4bn")]:
        pos = p[i]
        g.add(
            Dot(pos, radius=0.10, fill_color=GOLD),
            words(label, pos[0], -1.9, 28, DIM),
            words(
                f"{DATA['costs'][i]['impact']:.1f} bp", pos[0], pos[1] + 0.5, 30, GOLD
            ),
        )
    return g


def briefing(stage):
    if stage == 0:
        return flow(
            [
                ("Sample", "2001–2014", GOLD),
                ("Fixed fund size", "$1bn", TEAL),
                ("Net active / yr", "+4.27%", TEAL),
            ]
        )
    if stage == 1:
        return bars(
            [
                ("Predicted TE", 4.46, GOLD),
                ("Budget", 5.00, DIM),
                ("Realized net TE", 5.54, TEAL),
            ],
            0.98,
            "%",
        )
    return flow(
        [
            ("Development", "2001–2014", TEAL),
            ("Validation", "2015–2020", GOLD),
            ("Instructor holdout", "2021–2025", DIM),
        ]
    )


class Chapter(Scene):
    def construct(self):
        slug = os.environ["LESSON_SLUG"]
        make = {
            "terminal": return_path,
            "pipeline": dates,
            "signals": ranks,
            "risk": risk,
            "backtest": fund,
            "capacity": capacity,
            "briefing": briefing,
        }[slug]
        durations = json.loads(os.environ["LESSON_SECONDS"])
        for i, ((title, _), duration) in enumerate(zip(STORY[slug], durations)):
            heading = words(title, 0, 2.95, 47, font="Georgia")
            if heading.get_width() > 12.4:
                heading.set_width(12.4)
            chart = make(i)
            self.play(FadeIn(heading), run_time=0.45)
            motion = round(duration * 0.46 * 20) / 20
            if slug == "signals" and i == 0:
                # Every dot retains its identity as the decision scores are ranked.
                dots = chart[:25]
                for j, dot in enumerate(dots):
                    dot.generate_target()
                    slot = (j * 7) % len(dots)
                    dot.move_to(pt(-4.8 + (slot % 5) * 2.4, -0.8 + (slot // 5) * 0.49))
                self.play(FadeIn(dots), run_time=0.85)
                self.play(
                    LaggedStart(*[MoveToTarget(dot) for dot in dots], lag_ratio=0.025),
                    run_time=motion - 1.65,
                )
                self.play(FadeIn(chart[25:]), run_time=0.8)
            else:
                animations = [
                    ShowCreation(obj)
                    if isinstance(obj, Line) or type(obj) is VMobject
                    else FadeIn(obj)
                    for obj in chart
                ]
                self.play(LaggedStart(*animations, lag_ratio=0.18), run_time=motion)
            self.wait(max(0.05, duration - motion - 0.85))
            self.play(FadeOut(chart), FadeOut(heading), run_time=0.4)
