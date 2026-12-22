# Progress

## Status: FROZEN — sample 3 complete (2026-12-22)
Sample 3 is finished and frozen at the user's request. No further changes unless the user reopens it.
- Live: https://ecommerce-price-dashboard.streamlit.app/ (redeploys from `main`).
- Merged: PRs #1–#3 (v1), #4 (v2: real French fuel prices as default mode, station map, manifest reader), #5 (retried run-log days shown as resolved), #6 (readable run-history axis + this final status).
- Final state: three data modes (Fuel prices – France (real, daily) default; Books (sandbox); Simulated demo), seven fuel pages with Licence Ouverte attribution, contract checks, all-or-nothing fallback snapshot, fuel history from sample 1's manifest (run-log fallback), 173 tests passing (6 skipped), ruff clean, CI green on Python 3.11 and 3.13.
- Known limits at freeze: 5 departments (sample 1's scope); the map background depends on Carto loading in the visitor's browser (blocked in the build sandbox); the bundled snapshot dates from 2026-12-07 and has no manifest of its own (`python scripts/make_fallback.py` refreshes it); null rates on Data quality cover all of France.
- If reopened, suggested next step: a small daily email or Slack summary (biggest price moves, outages started, skipped days).

## v1 status: COMPLETE (2026-12-06)
Sample 3 is live at https://ecommerce-price-dashboard.streamlit.app/ and every Definition-of-done item in BRIEF.md section 7 is met:
deployed, refreshes daily without redeploy (within the 1 h cache), works in both modes (real explains empty states, simulated always labelled),
survives failed fetches with the fallback banner, tests + CI green (ruff + pytest on 3.11 and 3.13), README and marketing files written.
All work is merged into `main` (PRs #1, #2, #3). The optional weekly summary was skipped at the user's request.

## Done
- Step 1 checks (2026-12-05): raw.githubusercontent.com reachable; all contract files return 200 except `reports/run_log.csv` (404).
- Plan approved, with additions: no stale warning in simulated mode; fallback freshness text; clamp the N-days slider; README note on app sleep.
- Phase 1 (data layer) complete:
  - Renamed `BRIEF (1).md` / `CLAUDE (1).md` to `BRIEF.md` / `CLAUDE.md`.
  - `config.yaml`, `requirements.txt`, `pyproject.toml` (ruff + pytest).
  - `dashboard/`: config, fetch, contract, loaders, filters, transforms, quality, freshness, formatting, cache.
  - `fallback_data/` snapshot (50 real products + full simulated set), built by `scripts/make_fallback.py`.
  - 43 pytest tests, ruff clean. CI workflow (ruff + pytest on Python 3.11 and 3.13).
- Phase 2 (pages) complete:
  - Run history reads sample 1's run_log.csv format (18 columns; several runs a day; error_message shown for FAIL rows only).
  - `app.py` shell: mode toggle, filters, freshness line, stale warning, Refresh, banners on every page.
  - Pages in `app_pages/`: Overview, Data quality, Price movement, Stock alerts, Categories, Download.
  - Chart builders in `dashboard/charts.py`, view builder in `dashboard/view.py`, CSV export in `dashboard/export.py`.
  - AppTest smoke test: every page x both modes x live/offline, plus the demo switch button, slider clamp and fallback texts. 79 tests total (78 pass; 1 fallback-only test is skipped in the live variant).
  - Every page checked visually in a real browser (Playwright screenshots).

- Phase 3 (docs) complete, except the deploy itself (the user does it) and the optional weekly summary (waiting for OK):
  - `README.md`: pitch, live URL placeholder, free-tier sleep note, screenshots, Mermaid diagram (top-down), data flow, PowerShell run steps, "how I'd build this on your data", data & ethics, "Hire me" placeholder.
  - `docs/DEPLOY.md`: exact Streamlit Community Cloud clicks, main file `app.py`, Python 3.13, how to verify live data.
  - `docs/screenshots/`: 6 PNGs (overview, data quality, categories in real mode; price movement, stock alerts in simulated mode; fallback banner).
  - `marketing/`: upwork_portfolio.md, fiverr_gig.md, linkedin_post.md, demo_script.md.
  - Measured load time locally: about 3.2 s cold (live fetch), 1.3 s cached.

- Deployed by the user (PR #1 merged): https://ecommerce-price-dashboard.streamlit.app/ — user verified sidebar date = latest.json run_date, row counts match, simulated banner shows.
- Placeholders filled: live URL in README, DEPLOY.md and marketing/; hire-me link = GitHub profile with a TODO comment for Upwork/Fiverr.
- Weekly summary export: skipped at the user's request.
- Final report delivered.
- Polish after deploy: run history caption is mode-aware (real + run log: "From the pipeline's run log (every run, including failures)"; simulated never mentions the run log); empty-values chart ticks at 0/25/50/75/100; run-log table has readable column names and blank cells instead of "None". Verified real mode reads reports/run_log.csv live: 3 PASS runs (2026-12-04, 12-05, 12-06).

- Sample 1's new demo replay wired in: simulated run history reads `sample_output/simulated/reports/run_log_SIMULATED.csv` (6 runs, 2026-12-04 a simulated selector_health FAIL). Failed runs get a red callout with the full error message under the table. Fallback snapshot rebuilt 2026-12-06 (now includes both run logs). Screenshots retaken: data_quality_simulated (new), price_movement_simulated and stock_alerts_simulated (the old 11-29/30 data is gone). 85 tests pass, 1 skipped by design.

- v2 step 1 (fuel data layer) done:
  - Internal mode "real" renamed "books" (fuel is real too). UI labels unchanged until step 2.
  - `config.yaml`: fuel paths, per-mode settings (`modes:` kind, currency, decimals, stale rule, history days), 24 h cache for daily history files.
  - `dashboard/fuel.py`: fuel contract checks (latest 25 columns, changes, history 12 columns, report incl. `source.*` attribution keys), codes kept as text, history discovery (manifest first, else run-log PASS days), parallel download of 31 daily files, labels from latest.csv or rebuilt with sample 1's pattern.
  - Live check: 31 days / 135,873 history rows load in about 2.6 s cold; rebuild with cached history about 0.5 s.
  - 98 tests pass (1 skipped by design).

- v2 step 2 (sidebar, filters, formatting) done:
  - Sidebar modes in order: "Fuel prices – France (real, daily)" (default), "Books (sandbox)", "Simulated demo".
  - Fuel filters: Fuel type, Department, Price range (€/L, 0.01 steps), Stock status. Filter keys are per mode.
  - Per-mode formatting: `View.money()` / `View.pct()` and settings-aware table columns (fuel €0.000 and 0.00%, books unchanged).
  - Fuel freshness line: "Prices for <date> (official daily file), downloaded <relative>"; stale warning when the newest file is more than 2 days old; never in fallback or simulated mode.
  - Fuel fallback slice built early (so the page tests can use it): 60 stations (12 per department, half taken from the latest changes), 246 rows, 31 daily history files, report and run log copied whole. Books snapshot refreshed at the same time.
  - Replaced the deprecated `use_container_width` with `width="stretch"`.

- v2 step 3 (fuel pages + attribution) done:
  - Overview: station prices tracked (help: stations, departments), median Gazole €/L, % available (in stock), price changes, anomalies, last run status (✅/⚠️/❌); median-per-fuel row (Gazole, E10, SP95, SP98, E85, GPLc); "Prices tracked per day" over the 31 daily files.
  - Price movement: drops/rises with the label header "Label (fuel · postcode city · station id)", fuel and department columns; per-station-price history chart in €/L with 3 decimals; out-of-stock days explained.
  - Fuel outages (nav title changes per mode): started / ended in the latest run, ongoing split into "Started in the last 30 days" / "Older than 30 days" (+ "Start date not given" if any) as metrics and tabs; neutral caption, no causes.
  - Fuel types: box plot per fuel + table (station prices, stations, median, mean, % available), no rating, no cross-fuel figure.
  - Data quality: rows in the national file vs rows kept (5 departments), stale_price_share as an information metric, SKIPPED badge/callouts/amber bars, fuel expected-empty reasons, run history labelled by file day.
  - Download: `fuel_prices_<date>.csv`, licence reminder, fuel preview columns.
  - Attribution (source, Licence Ouverte, publisher's last-update date) under every fuel page, rendered in app.py after the page runs.
- Live check (fuel, 2026-12-06 file): 4,408 station prices, median Gazole €2.008/L, 90.40% available, 53 price changes, 60 outages started, 163 recent + 260 older ongoing outages, 21.95% prices older than 7 days.

- v2 step 4 (Station map) done: fuel-only page between Fuel types and Download. pydeck scatter of stations with a price for the chosen fuel (Gazole by default), 5 equal-count price bands in one blue hue (light = cheaper), legend with € ranges and station counts, tooltip with label, €/L price and when the station set it; out-of-stock stations and stations without coordinates are counted in a caption, not drawn. The view is fitted to the stations (all 5 departments visible).
- Sandbox: the proxy blocks `basemaps.cartocdn.com` (CONNECT 403), so the map background doesn't load in local screenshots. The browser loads it directly on the deployed app; not worked around.

- v2 step 5 (tests) done: 130 passed, 6 skipped (ruff clean).
  - AppTest matrix: every page × fuel/books/simulated × live/offline; the map page in fuel only. Each run checks: no exception, SIMULATED label only in simulated, Licence Ouverte attribution on every fuel page and nowhere else, "station name" never on screen.
  - Fuel-specific AppTests: fuel is the default mode (median Gazole KPI, no "average" KPI, publisher date shown), the 30-day outage split, fallback texts (snapshot wording, never "downloaded"), and a SKIPPED day injected into a copy of the snapshot's run log (yellow callout with its message, "1 skipped", one SKIPPED row).
  - Snapshot test: fuel slice loads offline with 5 departments, daily history, run log, source block, outages and price changes.
  - Source check: no file in app_pages/, dashboard/ or app.py contains "station name".

- v2 step 6 (docs + PR) done:
  - Found while taking screenshots: the biggest 7-day fuel "drop" (E10 Soulac, €2.921 → €1.879) was the end of a two-day spike (€1.921 → €2.921 → €1.921) that sample 1 flagged `price_jump`. Price movement now shows a "Pipeline flag" column from the comparison window plus a caption; rows are kept, not hidden. 131 passed, 6 skipped.
  - README leads with fuel (modes table, fuel rules, fuel file list, licence); DEPLOY.md verification steps use the fuel report; fallback_data/README.md describes the fuel slice.
  - Screenshots: overview_fuel, price_movement_fuel, fuel_outages, station_map, data_quality_fuel, fuel_types, fallback_banner (fuel), plus books/simulated retaken (overview_books, data_quality_books, categories_books, price_movement_simulated, stock_alerts_simulated, data_quality_simulated). The station map has no basemap in them (Carto blocked in the sandbox).
  - marketing/ rewritten around the real fuel numbers; books and simulated are secondary.

- Manifest reader updated to sample 1's real spec (2026-12-22), read from its README on branch `claude/determined-heisenberg-9cohiv` and its writer in `scraper/fuel/storage.py`:
  - `version` 1, `files[].date` / `files[].file` / `files[].rows` / `files[].bytes`, plus `count`, `first_date`, `last_date`, `total_rows`.
  - Strict check: wrong version, bad JSON, old keys, impossible dates, file names outside the history folder, unsorted or duplicate dates, or totals that disagree with the list all raise `ManifestError`. The run-log PASS days are used instead, with a note on screen; the page never crashes.
  - `make_fallback.py` reads the new format and writes the snapshot's own manifest in the same format (checked: it round-trips through the reader). The snapshot itself wasn't rebuilt.
  - Tests: 166 passed, 6 skipped (15 bad-manifest cases at unit and plan level, a whole bundle with a bad manifest, and AppTests: a valid manifest drives the history; two invalid ones leave every fuel page working).

- CI fix (2026-12-22): CI had been red on PR #4 since `8535fbe` (anomaly flags), unnoticed because CI installs newer packages (pandas 3.1.2, Streamlit 1.69) than the local setup (pandas 3.0.5, 1.68). With no flagged row in the window (e.g. the 60-station snapshot, or a filter), pandas 3.1 typed the flags column as numeric and Price movement crashed in fuel mode. `window_flags` now builds the column as text; regression test added. Reproduced and verified in a venv with CI's versions: 167 passed, 6 skipped.

- PR #4 merged 2026-12-22. Live checks after the merge: sample 1's manifest is on `main` (46 files, 2026-11-06 to 2026-12-21) and our reader accepts it.
- Retried days on Data quality → Run history (2026-12-22):
  - `quality.mark_resolved` adds `attempt`, `resolved` and `resolved_on` to the run history: a SKIPPED/FAIL row is resolved when a later row for the same date is a PASS; `resolved_on` is that PASS run's start day (UTC). The run log itself is read as written, nothing removed or rewritten.
  - A resolved day shows a green callout, e.g. "2026-12-20: skipped on first try (source_fresh), re-processed and passed on 2026-12-22.", with the original message in an "Original message (date, status)" expander. Unresolved skips/fails keep the yellow/red callouts. The table gains a "Later passed on" column; the caption counts days re-processed and passed.
  - Real case in the live log: 2026-12-20 SKIPPED (source_fresh, started 12-21), then PASS (started 12-22); checked on screen.
  - Tests: unit (resolved skip, unresolved skip/fail incl. a PASS that came before the skip, numbered second try) and an AppTest with one resolved and one unresolved day. 171 passed, 6 skipped, with both the local and CI package versions.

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
- Low-stock list uses sample 1's LOW_STOCK status only (sample 1 sets it at 5 or fewer units); no threshold of our own.
- Filters apply to latest by category/price/stock; history and changes are filtered to the products in view.
- Price movers compare the latest run with the last run on or before (latest − N days); N is clamped to available history.
- Fallback report is copied unchanged, so its row counts describe the full run, not the 50-row extract (noted in fallback_data/README.md).
- Real-mode rows marked `is_simulated=true` (shouldn't happen) are reported as a warning note.
- Run-log change counts (PRICE_CHANGE etc.) are never used: on FAIL rows they describe a rejected run.
- Run history labels each run by started_at (several runs a day are possible).
- KPI label "% available (in stock + low stock)", as the user asked, so the definition is visible.
- In fallback mode the quality page says its report describes the full run, not the 50-row snapshot.
- Pages live in `app_pages/`, not `pages/`, so Streamlit's old auto-discovery of `pages/` can't interfere with st.navigation.
- Category box plot only shows categories with 3+ books; a "box" of one book is misleading. Small ones stay in the table, with a count.
- Drops and rises tables are stacked full width: side by side, the Change column got cut off.
- `client.showErrorDetails = "none"`: a visitor never sees a traceback; details go to the server log.
- `DASHBOARD_BASE_URL` env var overrides the source (tests use a file:// URL to the snapshot, so they never touch the network).
- Deploy on Python 3.13: tested in CI, and pandas 3 needs 3.11 or newer.
- Deploy from `main` after merging this branch's PR; no secrets needed (public raw files).
- Stock caption corrected: LOW_STOCK is set by sample 1 (5 or fewer units), not by the website.
- Marketing load-time claims say "in local tests", because they weren't measured on Streamlit Cloud.
- Couldn't verify the live app from the cloud session: its network proxy blocks ecommerce-price-dashboard.streamlit.app. The user's own verification is the record.
- The run log is read from the same source as the other files (live with live, snapshot with snapshot), so run history always matches the data on screen.
- Failed runs get a full-width callout because the error message is too long for a table cell.
- v2: fuel history days come from `data/fuel/history/index.json` when it exists, otherwise from PASS rows of the fuel run log (user approved; sample 1 is adding the manifest). Switches automatically.
- Resolved = a PASS row for the same date that comes *later* in the log; a PASS before a skip doesn't resolve it (the skip is the newer state). Applied in every mode; only fuel has retried days today (books has none, the simulated FAIL day isn't retried).
- Check CI after every push, not only before the PR: CI installs the newest allowed packages, so it can fail where local tests pass.
- v2: the manifest is validated strictly, totals included: a half-written or off-spec manifest could silently drop days, while the run log is a safe fallback.
- v2: an unknown manifest `version` is treated as invalid, because sample 1 bumps it only when a field changes meaning.
- v2: a missing fuel history day is a note, not a fallback: latest/changes/report stay one consistent set. Live and snapshot are still never mixed (history comes from wherever the required files came from).
- v2: fuel `source.name/page/licence/licence_url/last_modified` are required report keys, because the licence requires attribution on every page.
- v2: daily fuel history files are cached 24 h (immutable); the manifest and latest files keep the 1 h cache.
- v2: fuel history has no title column; labels come from latest.csv, or are rebuilt as "fuel · postcode city · #station_id" (verified identical to sample 1's titles on all 4,408 live rows).
- v2: no cross-fuel average anywhere; headline price is median Gazole plus a median-per-fuel row.
- v2: fuel € per litre with 3 decimals, % with 2 decimals; books unchanged.
- v2: fuel stale warning follows sample 1's rule (newest file day more than 2 days old), not the books 36 h rule.
- v2: fuel fallback slice favours stations from the latest changes, so Price movement and Fuel outages still have rows offline.
- v2: national null-rate gaps (department/region 0.01%) are a caption, not a warning, when every row shown has those fields; a warning would suggest a problem in data the client sees.
- v2: outage ages are measured to the newest file day, not today, so the 30-day split doesn't drift if the page is opened late.
- v2: fuel run history is labelled by the day each file covers, because the back-fill processed 30 days in one session (start times would all be the same afternoon).
- v2: anomaly flags are shown next to price movers, not used to drop rows: hiding them would be filling gaps by judgement; showing them lets the client decide.
- v2: map colours use equal-count bands (quantiles), so each shade covers a similar number of stations; equal-width bands would put almost every station in the middle shade.
- v2: the map view is computed from the stations' bounding box (`fit_view`), because pydeck's `compute_view` centres on the mean and cut off Nord.
- v2: the fuel price slider moves in cents (0.01) because prices span about €0.72–2.56; books keep £1 steps.
- GitHub Actions: checkout@v7 and setup-python@v7 (latest majors, checked with git ls-remote).

## Next
- Nothing: sample 3 is frozen. (If reopened: daily summary, see the status above.)
