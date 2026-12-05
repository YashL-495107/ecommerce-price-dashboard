# Progress

## Done
- Step 1 checks (2026-12-05): raw.githubusercontent.com reachable; all contract files return 200 except `reports/run_log.csv` (404).
- Plan approved, with additions: no stale warning in simulated mode; fallback freshness text; clamp the N-days slider; README note on app sleep.
- Phase 1 (data layer) complete:
  - Renamed `BRIEF (1).md` / `CLAUDE (1).md` to `BRIEF.md` / `CLAUDE.md`.
  - `config.yaml`, `requirements.txt`, `pyproject.toml` (ruff + pytest).
  - `dashboard/`: config, fetch, contract, loaders, filters, transforms, quality, freshness, formatting, cache.
  - `fallback_data/` snapshot (50 real products + full simulated set), built by `scripts/make_fallback.py`.
  - 43 pytest tests, ruff clean. CI workflow (ruff + pytest on Python 3.11 and 3.13).

## Decisions
- Run history uses `run_log.csv` when present (only `run_date` + `status` required; row count read from `rows_clean`, `rows` or `rows_scraped`). Until then: history.parquet (successful runs only) + latest report, labelled as such.
- Altair for charts: Streamlit already depends on it, so it adds no install weight.
- `urllib` for fetching: standard library, no extra dependency.
- All-or-nothing fallback per mode: if any required file fails, the whole mode uses the snapshot, so live and snapshot data are never mixed.
- A broken contract also triggers the fallback, and the banner names the missing columns.
- Two cache layers: downloads 1 h; the bundle 5 min, so a fallback retries live soon. Failures are never cached.
- No stale warning in simulated or fallback mode (their banners already explain it).
- Freshness uses the latest run_date in the data (not the report), because on a FAIL run sample 1 keeps the last good data.
- "% in stock" counts IN_STOCK + LOW_STOCK (low-stock items can still be bought).
- Low-stock list uses sample 1's LOW_STOCK status only; no threshold of our own.
- Filters apply to latest by category/price/stock; history and changes are filtered to the products in view.
- Price movers compare the latest run with the last run on or before (latest − N days); N is clamped to available history.
- Fallback report is copied unchanged, so its row counts describe the full run, not the 50-row extract (noted in fallback_data/README.md).
- Real-mode rows marked `is_simulated=true` (shouldn't happen) are reported as a warning note.
- GitHub Actions: checkout@v7 and setup-python@v7 (latest majors, checked with git ls-remote).

## Next
- Phase 2: app shell (sidebar: mode, filters, freshness, refresh, banners), then pages in order: Overview → Data quality → Price movement → Stock alerts → Categories → Download; then the AppTest smoke test.
