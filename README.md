# Price & stock dashboard on live scraper data

**Raw scraped data turned into decisions: what changed, what's out of stock, where prices are moving, and proof the data is healthy.**

[![CI](https://github.com/YashL-495107/ecommerce-price-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/YashL-495107/ecommerce-price-dashboard/actions/workflows/ci.yml)

**Live demo:** [ecommerce-price-dashboard.streamlit.app](https://ecommerce-price-dashboard.streamlit.app/) *(Streamlit Community Cloud)*

> Free Streamlit apps go to sleep after a period without visitors; if you see a "wake up" button, click it and give it a few seconds.

> AI does 80% of the work fast. I make sure the last 20% is right, and I keep it running.

Portfolio sample 3 of 3. It sits on top of [sample 1](https://github.com/YashL-495107/e-commerce-scraper), a scraper that runs every day on GitHub Actions. This dashboard reads sample 1's published files directly, so it updates by itself after each run: no database, no redeploy.

---

## Screenshots

| Overview (real data) | Data quality (real data) |
|---|---|
| ![Overview](docs/screenshots/overview_real.png) | ![Data quality](docs/screenshots/data_quality_real.png) |

| Price movement (simulated demo) | Stock alerts (simulated demo) |
|---|---|
| ![Price movement](docs/screenshots/price_movement_simulated.png) | ![Stock alerts](docs/screenshots/stock_alerts_simulated.png) |

| Categories (real data) | If GitHub is down: fallback banner |
|---|---|
| ![Categories](docs/screenshots/categories_real.png) | ![Fallback](docs/screenshots/fallback_banner.png) |

| Data quality (simulated demo): what a failed run looks like |
|---|
| ![Data quality with a simulated failed run](docs/screenshots/data_quality_simulated.png) |

---

## What it shows

| Page | What a business owner gets |
|---|---|
| **Overview** | Products tracked, average price, % available (in stock + low stock), price changes and anomalies in the latest run, last run PASS/FAIL, products per run |
| **Data quality** | The pipeline's own report: rows scraped / clean / dropped and why, duplicates, empty values per field, anomalies, every check, and run history |
| **Price movement** | Biggest drops and rises over the last N days, and any product's price history |
| **Stock alerts** | What went out of stock or came back in the latest run, and what's running low |
| **Categories** | Price spread per category, plus count, average price, average rating and % available |
| **Download** | The filtered table as a CSV that opens cleanly in Excel |

The sidebar holds the data mode (real or simulated), filters (category, price, stock status) that apply to every page, a "Data as of …" freshness line, and a **Refresh data** button.

### Why there's a simulated mode

The source, [books.toscrape.com](https://books.toscrape.com), is a public practice site for scrapers. Its prices and stock **never change**, so the real data shows 0 price changes and everything in stock. That's the truth, and the dashboard says so instead of drawing empty charts.

To show what the dashboard does on a shop whose prices move, sample 1 also publishes a **simulated** copy of the real data with random changes applied. The simulated set also includes one failed day (a simulated site redesign that breaks the price selector), so the Data quality page can show what a red run looks like. In simulated mode every page carries a yellow **SIMULATED DATA** banner, downloaded files end in `_SIMULATED`, and simulated error messages start with `[SIMULATED]`.

---

## Architecture

```mermaid
flowchart TD
    A[books.toscrape.com] --> B[Sample 1 scraper<br/>daily, GitHub Actions]
    B --> C[CSV, Parquet, JSON<br/>in sample 1 repo]
    C --> D[Fetch + 1 h cache]
    S[Bundled snapshot] -.->|if fetch fails| D
    D --> E[Contract check]
    E --> F[Transforms]
    F --> G[Streamlit pages]
```

## How the data flows from sample 1

1. Every day at 06:17 UTC, sample 1's GitHub Actions job scrapes the site, validates and cleans the rows, and commits fresh files to its `main` branch.
2. This app downloads them from `raw.githubusercontent.com` (URLs in [`config.yaml`](config.yaml)):

   | File | Used for |
   |---|---|
   | `data/latest.csv` | the current product table, KPIs, filters, categories, download |
   | `data/history.parquet` | price movement, price history, products per run |
   | `data/changes_latest.csv` | price changes and stock events in the latest run |
   | `reports/latest.json` | the Data quality page and last run status |
   | `reports/run_log.csv` | run history including failed runs (simulated mode: `run_log_SIMULATED.csv`) |

3. **Cache:** each download is kept for 1 hour, so new data appears within an hour of sample 1's run with no redeploy. **Refresh data** fetches immediately.
4. **Contract check:** every file is checked for the expected columns. If sample 1 ever changes its format, the app names the missing columns instead of crashing.
5. **Fallback:** if any file can't be downloaded or fails the check, the whole mode switches to a small snapshot bundled in [`fallback_data/`](fallback_data/README.md), with a red banner saying so. Live and snapshot data are never mixed, and live data is retried every few minutes.

The code keeps logic out of the UI: `dashboard/` holds plain, tested functions (loading, validation, KPIs, movers, quality), and `app_pages/` only arranges them on screen.

```
app.py                 sidebar, banners, navigation
app_pages/             one file per page
dashboard/             fetch, contract, loaders, filters, transforms, quality, charts, export
fallback_data/         snapshot used when live data is unavailable
tests/                 pytest unit tests + Streamlit AppTest smoke tests
scripts/make_fallback.py   rebuilds the snapshot from live data
```

---

## Run it locally (Windows PowerShell)

Needs Python 3.11 or newer ([python.org](https://www.python.org/downloads/)).

```powershell
git clone https://github.com/YashL-495107/ecommerce-price-dashboard.git
cd ecommerce-price-dashboard
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The dashboard opens at http://localhost:8501.

- If `Activate.ps1` is blocked, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.
- If you don't have Python 3.13, use the version you have (3.11 or newer), e.g. `py -3.12 -m venv .venv`.

**Tests and lint:**

```powershell
python -m pip install pytest ruff
pytest
ruff check .
ruff format --check .
```

**See the fallback in action** (simulates GitHub being unreachable):

```powershell
$env:DASHBOARD_BASE_URL = "http://127.0.0.1:9"
streamlit run app.py
Remove-Item Env:DASHBOARD_BASE_URL
```

Deploying your own copy: see [docs/DEPLOY.md](docs/DEPLOY.md).

---

## How I'd build this on your data

1. **Connect to your source:** your scraper output, a Google Sheet, a database export or an API. If you don't have data yet, I build the pipeline first (like [sample 1](https://github.com/YashL-495107/e-commerce-scraper)).
2. **Agree the data contract:** which columns exist, what's allowed to be empty, what counts as an anomaly. The dashboard checks it on every load.
3. **Pick the decisions it should support:** competitor price drops, stock-outs on your best sellers, category margins. Each becomes a page or an alert.
4. **Prove the data is healthy:** a quality page like this one, so you can trust the numbers before you act on them.
5. **Keep it running:** daily refresh, a fallback when a source is down, and tests that catch breakage before you see it.

Typical delivery: a hosted dashboard, its source code, and a short handover video.

---

## Data and ethics

- The data comes from **books.toscrape.com**, a public sandbox built for scraping practice. No personal data is collected.
- Sample 1 checks `robots.txt` on every run, sends an honest User-Agent, makes at most 2 requests at a time with pauses, and runs once a day.
- **Simulated data is always labelled**, on screen and in downloaded files. It's never mixed with or presented as real data.
- Gaps are never filled in. Brand, original price and discount are empty because the site doesn't publish them, and the dashboard says so. "Default" and "Add a comment" are real category labels from the site, shown as published.

---

## Hire me for this

I build Python data pipelines (scraping, cleaning, delivery to CSV, Google Sheets or an API) and dashboards on top of them.

**Contact / hire me:** [github.com/YashL-495107](https://github.com/YashL-495107) <!-- TODO: Upwork/Fiverr link -->
