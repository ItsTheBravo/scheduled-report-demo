# Scheduled report on GitHub Actions: build, check, publish, fail loudly

[![Weekly report](https://github.com/ItsTheBravo/scheduled-report-demo/actions/workflows/weekly-report.yml/badge.svg)](https://github.com/ItsTheBravo/scheduled-report-demo/actions/workflows/weekly-report.yml) [![Runs from a clean clone](https://github.com/ItsTheBravo/scheduled-report-demo/actions/workflows/run-from-clone.yml/badge.svg)](https://github.com/ItsTheBravo/scheduled-report-demo/actions/workflows/run-from-clone.yml)

A small, generic pattern for a report that runs itself every week. **It is a pattern, not a real report:** the data is
invented (a seeded generator makes twelve made-up stores and six weeks of availability figures), and it is here to show the
shape of the job, not any real business.

## What the workflow does

`.github/workflows/weekly-report.yml` runs every Monday at 07:00 UTC (and on demand from the Actions tab, for any week you type):

1. Runs the tests.
2. Builds the report for the chosen ISO week (defaults to the current one).
3. Runs **data checks** before anyone reads a number: the week exists, one row per store per week, no duplicates, every figure
   between 0% and 100%, and no implausible jump in the weekly average.
4. Writes the report to the run page (job summary) and uploads `report.md`, `report.html` and `data.csv` as an artifact.
5. **Fails the run if any check failed**, and puts the failed checks at the top of the report under "do not use the figures
   below", so a bad number is never quietly published.

## Why this shape

- A scheduled job that only succeeds or crashes is not enough. The valuable part is the checks, and the rule that a failed
  check turns the run red rather than producing a plausible-looking wrong report.
- The report is deterministic: same week and seed, same output, so it can be tested.
- Nothing needs a server. GitHub runs it, keeps the artifact, and shows the report on the run page.

## What this proves

- A scheduled report that refuses to publish a bad number: data checks run before anyone reads a figure, and a failed check turns the run red with the failures at the top.
- Deterministic, testable reporting: the same week and seed always give the same report.
- No server to look after: GitHub runs it every Monday, keeps the artifact and shows the report on the run page.

## How to run it

You need Git and Python 3.12.

**Windows (PowerShell)**
```powershell
git clone https://github.com/ItsTheBravo/scheduled-report-demo.git
cd scheduled-report-demo
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pytest
python -m pytest -q
python -m report.build --week 2026-W48 --out out
```
If PowerShell blocks `Activate.ps1`, skip it and type `.venv\Scripts\python` in place of `python`.

**macOS**
```bash
git clone https://github.com/ItsTheBravo/scheduled-report-demo.git
cd scheduled-report-demo
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install pytest
python -m pytest -q
python -m report.build --week 2026-W48 --out out
```

The report is written to `out/`. The `run-from-clone` workflow runs these steps on Windows and macOS whenever this section changes.

## Making it real

Replace `generate()` in `report/build.py` with a read from your own source (a CSV export, a database query, an API), keep
`run_checks()` and extend it with the failures that have hurt you before, and keep credentials in repository secrets, never in
the code. To send the report somewhere (email, chat), add a final step that runs only after the checks pass.

## Limits, stated plainly

- Scheduled runs on GitHub can start a few minutes late, and GitHub pauses schedules on repositories with no activity for 60
  days; re-enable from the Actions tab or push a commit.
- The checks catch structural faults and gross jumps. They do not know whether a figure is *right*, only that it is plausible.
- All data in this repository is invented.

MIT licence.

Built with Claude Code.
