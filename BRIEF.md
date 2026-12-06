# Project brief: Sample 3, a price & stock dashboard on live scraper data

Read this whole brief before writing any code. It is your full context; you have no other memory of how we got here.

---

## 1. Who I am and why this exists

- I'm **Fool 2nd**, a 2nd-year B.Tech AI & Data Science student in Pune, India, and a solo developer. My laptop runs **Windows (PowerShell)**; you run in a Linux cloud session.
- **Goal:** earn from global freelance clients (Upwork, Fiverr, Contra, LinkedIn) by selling skilled data work.
- **The offer:** Python data pipelines (scraping, cleaning, delivery to CSV, Google Sheets or API). Add-on B is dashboards on top of the delivered data.
- **The pitch:** "AI does 80% of the work fast. I make sure the last 20% is right, and I keep it running."
- **This is portfolio sample 3 of 3** (sample 2, invoice extraction, comes later). A client should open the live dashboard and within 60 seconds think: *"This turns raw data into decisions, and I can trust the numbers."*

**Client story:** "Raw data turned into decisions: what changed, what's out of stock, where prices are moving, and proof the data is healthy."

---

## 2. Where the data comes from (sample 1, already live)

Sample 1 is a separate public repo, **https://github.com/YashL-495107/e-commerce-scraper**. A GitHub Actions job scrapes books.toscrape.com (a public scraping sandbox) daily at 06:17 UTC and commits fresh files to `main`.

**Read the data directly from that repo's raw files:**
`https://raw.githubusercontent.com/YashL-495107/e-commerce-scraper/main/<path>`

Put the base URL in `config.yaml`. Don't copy the data into this repo, except a small fallback snapshot (section 5).

### Output contract (stable; don't assume anything beyond it)

| File | Columns / content |
|---|---|
| `data/latest.csv` | product_id, url, title, brand, category, price, currency, original_price, discount_pct, stock_status (IN_STOCK/LOW_STOCK/OUT_OF_STOCK/UNKNOWN), stock_qty, rating, review_count, scraped_at (UTC ISO), run_date (UTC date), is_simulated, anomaly_flags (semicolon-separated) |
| `data/history.parquet` | same columns, all successful runs; run_date stored as a midnight timestamp |
| `data/changes_latest.csv` | run_date, prev_run_date, product_id, title, change_type (PRICE_CHANGE/OUT_OF_STOCK/BACK_IN_STOCK/NEW/REMOVED), old_price, new_price, pct_change, old_stock, new_stock, is_simulated |
| `reports/latest.json` | status, run_date, rows_scraped, rows_clean, rows_dropped, dropped_by_reason, duplicates_removed, null_rate, anomalies_found, anomalies_by_flag, changes_by_type, prev_run_date, checks[] |
| `reports/run_log.csv` | *only if present (see section 3):* one row per run, including FAIL runs |

**Simulated demo data**, which has the same columns and `is_simulated = true`:
- `sample_output/simulated/latest_SIMULATED.csv`
- `sample_output/simulated/history_SIMULATED.parquet`
- `sample_output/simulated/changes_latest_SIMULATED.csv`
- `sample_output/simulated/changes_all_days_SIMULATED.csv`
- `sample_output/simulated/reports/latest_SIMULATED.json`

### Facts about the data you must handle honestly
- CSVs are UTF-8 **with BOM**, so read them with `encoding="utf-8-sig"`.
- The site is a static sandbox. **Real data shows 0 price changes and every book IN_STOCK.** The movement only exists in the simulated set.
- brand, original_price and discount_pct are 100% empty in real data, because the site doesn't show them. Never fill them in.
- "Default" and "Add a comment" are real category labels from the site. Show them as they are, with a footnote.
- Real history is only a few days long and grows by one run per day.

---

## 3. Step 1: show me a plan before coding

**Check these before planning:**
- **Network:** confirm you can reach `raw.githubusercontent.com`. If not, name the blocked domain and stop.
- **Run log:** check whether `reports/run_log.csv` exists in sample 1. If it doesn't, plan the quality panel's run history from `reports/latest.json` plus `history.parquet` (rows per run_date). Also tell me the exact one-paragraph change to ask sample 1's session for: write and commit `reports/run_log.csv` every run, including FAIL runs.

**Then show me a short plan:** the file tree, libraries and why, the page layout, and the build order. **Wait for my OK.**

---

## 4. The dashboard (Streamlit)

**Stack:** Python 3.11+, Streamlit, pandas, pyarrow, and Plotly or Altair (pick one and say why). Use httpx or urllib for fetching. Keep dependencies minimal so the free Streamlit Community Cloud tier stays fast.

### Global controls (sidebar)
- **Data mode toggle:** **Real data (live, updated daily)**, the default, or **Simulated demo**.
  - In simulated mode, show an unmissable banner on every page: *"SIMULATED DATA: random changes applied to a copy of real data, to show what the dashboard looks like on a site whose prices move."*
  - In real mode, wherever the result is empty because the site is static, show a friendly explanation and a one-click "switch to simulated demo" button instead of an empty chart.
- **Filters:** category, price range and stock status, applied across pages.
- **Freshness:** "Data as of <run_date> (UTC), last scraped <relative time>". Show a **warning** if the latest run_date is more than 36 hours old.

### Pages
1. **Overview.**
   - KPIs: products tracked, average price, % in stock, price changes in the latest run, anomalies in the latest run, last run status (PASS/FAIL).
   - One small trend: products tracked per run_date.
2. **Price movement.**
   - Biggest drops and rises over the last N days (N chosen with a slider).
   - A price history chart for a product chosen with a searchable select box.
3. **Stock alerts.** Items that went out of stock or came back in the latest run, plus a low-stock list.
4. **Categories.** Price distribution by category, plus a table of product count, average price, average rating and % in stock per category. The "Default" and "Add a comment" footnote goes here.
5. **Data quality** (this is the part that sells; make it clear and serious).
   - The latest report: status badge, rows scraped/clean/dropped, dropped reasons, duplicates, null rate per field shown as a bar chart, anomalies by flag, and the checks table.
   - Run history: PASS/FAIL per day and rows per run.
   - A plain-English line: *"Empty brand/original price fields are expected: the source site doesn't publish them."*
6. **Download.** The currently filtered table as CSV, written with `utf-8-sig` so Excel opens it cleanly.

### Behaviour and reliability
- **Cache** fetched files with `st.cache_data(ttl=3600)`, plus a "Refresh data" button that clears the cache.
- **If a fetch fails** (GitHub down, rate-limited, or a file missing), fall back to a small bundled snapshot in `fallback_data/` and show a clear warning banner saying so. Never crash, and never show a blank page.
- **Validate on load:** check that the expected columns exist. If the contract breaks, show *which* columns are missing instead of a Python traceback.
- **Keep logic out of the UI files:** put loading and transforms in `dashboard/` modules as plain functions that are easy to test. Streamlit pages only arrange things on screen.
- **Design:** clean labels, sensible number formats (£ with 2 decimals, % with 1), nothing flashy. It should look like a tool a business owner uses every morning. Use Streamlit's default light theme unless there's a good reason not to.

---

## 5. Build order (finish each phase before the next)

**Phase 1: data layer**
- Config, fetching with cache and fallback, contract validation, the real/simulated loaders, and transform functions (KPIs, movers, stock events, category stats, quality summary), all with pytest tests on small fixtures.
- Commit `fallback_data/` with a small snapshot: up to 50 rows of real data, plus the simulated files needed for demo mode.

**Phase 2: pages**
- Overview → Data quality → Price movement → Stock alerts → Categories → Download.
- Add a Streamlit `AppTest` smoke test that every page renders in both modes without exceptions.

**Phase 3: deploy and docs**
- Write exact Streamlit Community Cloud deploy steps for me (I do the deploy).
- Write the README, take screenshots and fill the `marketing/` folder (section 7).
- **Optional, only if everything else is solid:** a "Weekly summary" Markdown export button. Skip it if time is short.

Commit after each small working step, with clear messages.

---

## 6. Rules

- **Code quality:**
  - Type hints, small modules, and `logging` (not `print`).
  - Config in `config.yaml`; secrets (none expected) in `.env`.
  - Dependencies in `requirements.txt` for Streamlit Cloud, plus `pyproject.toml` for dev tools; format and lint with `ruff`; tests with pytest.
- **Never invent data,** never fill gaps, and never present simulated data as real.
- **Don't over-engineer:** no database, no auth, no Docker.
- **Windows:** local run instructions must work in PowerShell.
- **Explain non-obvious decisions briefly.**

---

## 7. Definition of done and marketing

### Definition of done
- [ ] Deployed on Streamlit Community Cloud with a public URL (I deploy; you give me the steps).
- [ ] Data refreshes automatically after sample 1's daily job: no redeploy needed, within the cache TTL.
- [ ] Works in both modes. Real mode explains its empty states; simulated mode is always labelled.
- [ ] Survives a failed fetch by using the fallback with a banner.
- [ ] Tests pass. CI runs on GitHub Actions (ruff + pytest, Python 3.11 and 3.13). Use the latest major versions of the GitHub actions, because Node.js 20 is deprecated.
- [ ] A README with these sections:
  - a one-line pitch;
  - the live URL;
  - screenshots or a GIF (placeholders I can replace are fine);
  - an architecture diagram in Mermaid, **top-down, with short labels**;
  - how the data flows from sample 1;
  - how to run it locally in Windows PowerShell;
  - "how I'd build this on your data";
  - a data and ethics note (a public sandbox, simulated data clearly labelled);
  - "Hire me for this", with a link placeholder.

### Marketing files (write into `marketing/`)
1. **`upwork_portfolio.md`:** a title, a 2–3 line description and skill tags.
2. **`fiverr_gig.md`:**
   - a title;
   - three packages (basic, standard and premium) with what each includes;
   - a short description;
   - 3 FAQs.

   Suggest price ranges but leave the final prices for me.
3. **`linkedin_post.md`:** a short case study in problem, approach, result form, with no hype.
4. **`demo_script.md`:** a 60-second demo video script listing what to show on screen, step by step.

### Final report (exact format)
```
SAMPLE: 3 — <name>
REPO: <url>
LIVE DEMO: <url>
WHAT IT DOES: <2 lines>
STACK: <libs/services>
KEY NUMBERS: <pages, load time, tests, refresh cadence, etc.>
WHAT'S SOLID: <bullets>
KNOWN LIMITS: <bullets, honest>
TIME SPENT: <approx>
MARKETING FILES: <list>
NEXT SUGGESTED IMPROVEMENT: <1–2 bullets>
```
