# Progress

## Done
- Step 1 checks (2026-12-05): raw.githubusercontent.com reachable; all contract files return 200 except `reports/run_log.csv` (404, not present in sample 1).
- Plan written and shown to the user; waiting for approval.

## Decisions
- Run history comes from `reports/latest.json` + `history.parquet` (rows per run_date): run_log.csv doesn't exist yet. Labelled "successful runs only", because history holds only PASS runs.
- Charts use Altair: Streamlit already depends on it, so it adds no install weight.
- Fetching uses stdlib `urllib`: no extra dependency.

## Next
- Wait for the user's OK on the plan, then Phase 1 (data layer + tests + fallback_data/).
