import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from report.build import LOW, generate, main, previous_weeks, run_checks, summarise, to_markdown

WEEK = "2026-W48"


def test_weeks_run_back_across_a_year_boundary():
    assert previous_weeks("2026-W02", 4) == ["2025-W51", "2025-W52", "2026-W01", "2026-W02"]


def test_the_same_seed_gives_the_same_data():
    assert generate(WEEK) == generate(WEEK) and generate(WEEK, 1) != generate(WEEK, 2)


def test_clean_data_passes_every_check():
    assert all(c.ok for c in run_checks(generate(WEEK), WEEK))


def test_a_missing_week_is_caught():
    rows = [r for r in generate(WEEK) if r["week"] != WEEK]
    failed = {c.name for c in run_checks(rows, WEEK) if not c.ok}
    assert "The requested week is in the data" in failed and "One row per store per week" in failed


def test_a_duplicate_and_an_impossible_figure_are_caught():
    rows = generate(WEEK)
    rows.append(dict(rows[0]))
    rows[1]["availability"] = 1.4
    failed = {c.name for c in run_checks(rows, WEEK) if not c.ok}
    assert {"No duplicate store-week rows", "Every figure is between 0% and 100%"} <= failed


def test_a_suspicious_jump_in_the_average_is_caught():
    rows = generate(WEEK)
    for r in rows:
        if r["week"] == WEEK:
            r["availability"] = 0.2
    assert any(not c.ok and "weekly move" in c.name for c in run_checks(rows, WEEK))


def test_low_stores_are_listed_and_sorted_worst_first():
    rows = generate(WEEK)
    this = [r for r in rows if r["week"] == WEEK]
    this[0]["availability"], this[1]["availability"] = 0.5, 0.6
    low = summarise(rows, WEEK)["low"]
    assert [v for _, v in low] == sorted(v for _, v in low) and all(v < LOW for _, v in low) and len(low) >= 2


def test_a_failed_check_is_shown_at_the_top_of_the_report():
    rows = [r for r in generate(WEEK) if r["week"] != WEEK]
    text = to_markdown(WEEK, run_checks(rows, WEEK), summarise(rows, WEEK))
    assert text.index("Checks failed") < text.index("## Headline")


def test_the_command_writes_files_and_the_exit_code_reflects_the_checks(tmp_path):
    assert main(["--week", WEEK, "--out", str(tmp_path)]) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"report.md", "report.html", "data.csv"}
