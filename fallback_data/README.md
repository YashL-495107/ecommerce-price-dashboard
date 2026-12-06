# Fallback snapshot

Used only when the live files from sample 1 can't be downloaded or don't match the data
contract. The dashboard then shows a warning banner: "Showing bundled snapshot from <date>,
live data unavailable".

- `data/`, `reports/`: real data. The first 50 products of `latest.csv` and those products'
  rows in history and changes. `reports/latest.json` is copied unchanged, so its row counts
  describe the full run, not this 50-row extract.
- `sample_output/simulated/`: the simulated demo files, copied in full (`is_simulated = true`).

Snapshot taken 2026-12-05 from https://github.com/YashL-495107/e-commerce-scraper.
Rebuild with `python scripts/make_fallback.py`.
