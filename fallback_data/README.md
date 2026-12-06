# Fallback snapshot

Used only when the live files from sample 1 can't be downloaded or don't match the data
contract. The dashboard then shows a warning banner: "Showing bundled snapshot from <date>,
live data unavailable".

- `data/`, `reports/`: real data. The first 50 products of `latest.csv` and those products'
  rows in history and changes. `reports/latest.json` and `reports/run_log.csv` are copied
  unchanged, so their row counts describe the full runs, not this 50-row extract.
- `sample_output/simulated/`: the simulated demo files, copied in full (`is_simulated = true`),
  including `reports/run_log_SIMULATED.csv` with its simulated FAIL day.

Snapshot taken 2026-12-06 from https://github.com/YashL-495107/e-commerce-scraper.
Rebuild with `python scripts/make_fallback.py`.
