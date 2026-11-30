"""Build a weekly report from a data file, check it, and write it out. Standard library only.

    python -m report.build --week 2026-W48 --out out

The data is SYNTHETIC: a seeded random generator invents a few weeks of availability figures for twelve made-up stores.
Replace `generate()` with a real source to reuse the pattern. The checks and the report layout do not change.

Exit code 0 = report built and every check passed; 1 = report built but a check failed (the workflow goes red and the
failing checks are listed at the top of the report, so nobody reads a number that did not pass).
"""
from __future__ import annotations

import argparse
import csv
import html
import random
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

STORES = [f"{town} {kind}" for town, kind in zip(
    ["Alderford", "Beechmont", "Carrowby", "Dunmere", "Elmsworth", "Fernhill",
     "Glenmoor", "Hartley", "Ivybridge", "Juniper Cross", "Kellbrook", "Lowfield"],
    ["Central", "Express", "Central", "Local", "Express", "Central", "Local", "Central", "Express", "Local", "Central", "Express"])]
WEEKS_BACK = 6
LOW = 0.80          # a store below this availability is listed as needing attention
MAX_WEEK_MOVE = 0.15  # an average moving more than this in one week is more likely a data fault than a real change


def week_label(year: int, week: int) -> str:
    return f"{year}-W{week:02d}"


def previous_weeks(week: str, n: int = WEEKS_BACK) -> list[str]:
    year, w = int(week[:4]), int(week.split("W")[1])
    out = []
    for back in range(n - 1, -1, -1):
        y, k = year, w - back
        while k < 1:
            y, k = y - 1, k + 52
        out.append(week_label(y, k))
    return out


def generate(week: str, seed: int = 7) -> list[dict]:
    """Invented availability per store per week. Seeded, so the same week always gives the same data."""
    rng = random.Random(seed)
    rows = []
    for store in STORES:
        level = rng.uniform(0.78, 0.95)
        for label in previous_weeks(week):
            level = min(0.99, max(0.6, level + rng.uniform(-0.03, 0.03)))
            rows.append({"week": label, "store": store, "availability": round(level, 3)})
    return rows


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


def run_checks(rows: list[dict], week: str) -> list[Check]:
    checks = []
    weeks = previous_weeks(week)
    present = {r["week"] for r in rows}
    checks.append(Check("The requested week is in the data", week in present, f"weeks found: {', '.join(sorted(present)) or 'none'}"))
    expected = len(STORES) * len(weeks)
    checks.append(Check("One row per store per week", len(rows) == expected, f"{len(rows)} rows, expected {expected}"))
    seen, dupes = set(), 0
    for r in rows:
        key = (r["week"], r["store"])
        dupes += key in seen
        seen.add(key)
    checks.append(Check("No duplicate store-week rows", dupes == 0, f"{dupes} duplicates"))
    bad = [r for r in rows if not (0.0 <= r["availability"] <= 1.0)]
    checks.append(Check("Every figure is between 0% and 100%", not bad, f"{len(bad)} out of range"))
    by_week = {w: statistics.mean(r["availability"] for r in rows if r["week"] == w) for w in weeks if w in present}
    ordered = [by_week[w] for w in weeks if w in by_week]
    biggest = max((abs(b - a) for a, b in zip(ordered, ordered[1:])), default=0.0)
    checks.append(Check(f"No weekly move in the average above {MAX_WEEK_MOVE:.0%}", biggest <= MAX_WEEK_MOVE, f"largest move {biggest:.1%}"))
    return checks


def summarise(rows: list[dict], week: str) -> dict:
    weeks = previous_weeks(week)
    this = {r["store"]: r["availability"] for r in rows if r["week"] == week}
    last = {r["store"]: r["availability"] for r in rows if r["week"] == weeks[-2]} if len(weeks) > 1 else {}
    average = statistics.mean(this.values()) if this else 0.0
    prior = statistics.mean(last.values()) if last else None
    low = sorted(((s, v) for s, v in this.items() if v < LOW), key=lambda x: x[1])
    movers = sorted(((s, this[s] - last[s]) for s in this if s in last), key=lambda x: x[1])
    return {"average": average, "prior": prior, "low": low, "worst_moves": movers[:3], "best_moves": movers[-3:][::-1],
            "trend": [(w, statistics.mean(r["availability"] for r in rows if r["week"] == w)) for w in weeks if any(r["week"] == w for r in rows)]}


def to_markdown(week: str, checks: list[Check], s: dict) -> str:
    lines = [f"# Weekly availability report: {week}", "", "_Synthetic data. This is a pattern for a scheduled report, not a real one._", ""]
    failed = [c for c in checks if not c.ok]
    if failed:
        lines += ["## Checks failed: do not use the figures below", ""] + [f"- **{c.name}**: {c.detail}" for c in failed] + [""]
    lines += ["## Checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    lines += [f"| {c.name} | {'pass' if c.ok else '**FAIL**'} | {c.detail} |" for c in checks]
    delta = "" if s["prior"] is None else f" ({s['average'] - s['prior']:+.1%} on last week)"
    lines += ["", "## Headline", "", f"Average availability **{s['average']:.1%}**{delta}.", "", "## Trend", "", "| Week | Average |", "|---|---|"]
    lines += [f"| {w} | {v:.1%} |" for w, v in s["trend"]]
    lines += ["", f"## Stores below {LOW:.0%}", ""]
    lines += [f"- {store}: {value:.1%}" for store, value in s["low"]] or ["None this week."]
    lines += ["", "## Biggest moves since last week", "", "| Store | Change |", "|---|---|"]
    lines += [f"| {store} | {move:+.1%} |" for store, move in s["worst_moves"] + s["best_moves"]]
    return "\n".join(lines) + "\n"


def to_html(markdown_text: str) -> str:
    body = html.escape(markdown_text)
    return f"<!doctype html><meta charset='utf-8'><title>Weekly report</title><pre style='font:14px/1.5 system-ui;white-space:pre-wrap;max-width:60rem;margin:2rem auto'>{body}</pre>"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--week", required=True, help="e.g. 2026-W48")
    parser.add_argument("--out", type=Path, default=Path("out"))
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args(argv)
    rows = generate(args.week, args.seed)
    checks = run_checks(rows, args.week)
    summary = summarise(rows, args.week)
    args.out.mkdir(parents=True, exist_ok=True)
    markdown_text = to_markdown(args.week, checks, summary)
    (args.out / "report.md").write_text(markdown_text, encoding="utf-8")
    (args.out / "report.html").write_text(to_html(markdown_text), encoding="utf-8")
    with (args.out / "data.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["week", "store", "availability"])
        writer.writeheader()
        writer.writerows(rows)
    print(markdown_text)
    return 0 if all(c.ok for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
