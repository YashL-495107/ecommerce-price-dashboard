# Price & stock dashboard on live data

**Raw data turned into decisions: what changed, what's unavailable, where prices are moving, and proof the data is healthy.**

[![CI](https://github.com/YashL-495107/ecommerce-price-dashboard/actions/workflows/ci.yml/badge.svg)](https://github.com/YashL-495107/ecommerce-price-dashboard/actions/workflows/ci.yml)

**Live demo:** [ecommerce-price-dashboard.streamlit.app](https://ecommerce-price-dashboard.streamlit.app/) *(Streamlit Community Cloud)*

> Free Streamlit apps go to sleep after a period without visitors; if you see a "wake up" button, click it and give it a few seconds.

> AI does 80% of the work fast. I make sure the last 20% is right, and I keep it running.

Portfolio sample 3 of 3. It sits on top of [sample 1](https://github.com/YashL-495107/e-commerce-scraper), a pipeline that runs every day on GitHub Actions. This dashboard reads sample 1's published files directly, so it updates by itself after each run: no database, no redeploy.

**Default data: real French fuel prices.** Every day, sample 1 downloads the official daily file of fuel prices in France (published by the French government as open data under the Licence Ouverte), checks it, and keeps 5 departments: Bouches-du-Rhône, Gironde, Haute-Garonne, Nord and Rhône. For the file of 2026-12-06 that's **4,408 station prices** at **1,151 stations**, with **31 days** of history (135,873 rows).

| Data mode (sidebar) | What it is |
|---|---|
| **Fuel prices – France (real, daily)** *(default)* | Official open data, real prices that really move. Every fuel page shows the source, the licence and the publisher's last-update date. |
| **Books (sandbox)** | Real scrape of books.toscrape.com, a practice site whose prices never change. Kept to show the scraper side. |
| **Simulated demo** | Random changes applied to a copy of the books data, labelled **SIMULATED DATA** on every page. |

---

## Screenshots

| Overview (fuel, real data) | Price movement (fuel) |
|---|---|
| ![Overview](docs/screenshots/overview_fuel.png) | ![Price movement](docs/screenshots/price_movement_fuel.png) |

| Fuel outages | Station map |
|---|---|
| ![Fuel outages](docs/screenshots/fuel_outages.png) | ![Station map](docs/screenshots/station_map.png) |

| Data quality (fuel) | Fuel types |
|---|---|
| ![Data quality](docs/screenshots/data_quality_fuel.png) | ![Fuel types](docs/screenshots/fuel_types.png) |

| If GitHub is down: fallback banner | Data quality (simulated): what a failed run looks like |
|---|---|
| ![Fallback](docs/screenshots/fallback_banner.png) | ![Simulated failed run](docs/screenshots/data_quality_simulated.png) |

More: [books overview](docs/screenshots/overview_books.png), [books data quality](docs/screenshots/data_quality_books.png), [books categories](docs/screenshots/categories_books.png), [simulated price movement](docs/screenshots/price_movement_simulated.png), [simulated stock alerts](docs/screenshots/stock_alerts_simulated.png).

*The station map's background (Carto tiles) loads in the visitor's browser; it was blocked in the environment that took these screenshots, so the dots appear on a blank background here.*

---

## What it shows (fuel mode)

| Page | What a business owner gets |
|---|---|
| **Overview** | Station prices tracked, median Gazole price (€/L), % available, price changes and anomalies in the latest file, last run status (PASS / SKIPPED / FAIL), the median price of each fuel, and prices tracked per day |
| **Data quality** | The pipeline's report: rows in the national file vs rows kept, empty values per field (with the known reasons), share of prices not updated for more than 7 days, every check, and the run history including skipped days |
| **Price movement** | Biggest drops and rises over the last N days, with the pipeline's anomaly flag when a move looks like a short spike, and the price history of any station + fuel |
| **Fuel outages** | Outages that started or ended in the latest file, and ongoing outages split into "started in the last 30 days" and "older than 30 days" |
| **Fuel types** | Price spread per fuel, plus stations, median, mean and % available |
| **Station map** | Stations coloured by price for one fuel, with a legend of price bands |
| **Download** | The filtered table as a CSV that opens cleanly in Excel |

Rules the fuel pages follow:
- **No average across fuels.** Gazole, E85 and GPLc are different products, so every price figure is per fuel.
- **Labels are derived, not invented.** The open data identifies stations by id and address, so rows are labelled "fuel · postcode city · station id".
- **Out-of-stock rows have no price** in the official file. They count towards availability and outages, never towards price figures.
- **Outages are described, not explained.** The file marks a fuel as out of stock; it doesn't say why, and neither does the dashboard.

In books and simulated mode, the same pages show books data (Stock alerts and Categories instead of Fuel outages and Fuel types; no map).

The sidebar holds the data mode, filters that apply to every page (fuel: fuel type, department, price range in €/L, stock status), a freshness line, and a **Refresh data** button.

### Why there are still books and simulated modes

The books source, [books.toscrape.com](https://books.toscrape.com), is a public practice site for scrapers. Its prices and stock **never change**, so real books data shows 0 price changes, and the dashboard says so instead of drawing empty charts. The simulated mode shows what the books pages look like on a shop whose prices move, including one failed day (a simulated site redesign), so the Data quality page can show a red run. Simulated data carries a yellow **SIMULATED DATA** banner on every page, downloaded files end in `_SIMULATED`, and simulated error messages start with `[SIMULATED]`.

---

## Architecture

```mermaid
flowchart TD
    A[Official fuel price file<br/>+ books.toscrape.com] --> B[Sample 1 pipeline<br/>daily, GitHub Actions]
    B --> C[CSV, Parquet, JSON<br/>in sample 1 repo]
    C --> D[Fetch + 1 h cache]
    S[Bundled snapshot] -.->|if fetch fails| D
    D --> E[Contract check]
    E --> F[Transforms]
    F --> G[Streamlit pages]
```

## How the data flows from sample 1

1. Every morning, sample 1's GitHub Actions jobs process yesterday's official fuel file (and scrape the books site), validate the rows, and commit fresh files to its `main` branch. A day whose fuel file isn't published yet is recorded as **SKIPPED** and retried the next morning.
2. This app downloads them from `raw.githubusercontent.com` (paths in [`config.yaml`](config.yaml)):

   | Fuel file | Used for |
   |---|---|
   | `data/fuel/latest.csv` | the current station prices, KPIs, filters, fuel types, map, download |
   | `data/fuel/history/<date>.parquet` | one file per day: price movement, price history, prices per day |
   | `data/fuel/history/index.json` | the manifest of daily files (`files[].date`, `files[].file`, with `count`, `first_date`, `last_date`, `total_rows`). It is checked strictly: if it's missing, or doesn't match sample 1's format or its own totals, the PASS days of the run log are used instead and the page says so |
   | `data/fuel/changes_latest.csv` | price changes and outages in the latest file |
   | `reports/fuel/latest.json` | Data quality, last run status, and the source / licence attribution |
   | `reports/fuel/run_log.csv` | run history, including skipped and failed days |

   Books mode uses `data/latest.csv`, `data/history.parquet`, `data/changes_latest.csv`, `reports/latest.json` and `reports/run_log.csv`; simulated mode uses the `sample_output/simulated/` copies.

3. **Cache:** each download is kept for 1 hour, so new data appears within an hour of sample 1's run with no redeploy. Daily fuel history files never change once written, so they're kept for 24 hours. **Refresh data** fetches immediately.
4. **Contract check:** every file is checked for the expected columns. If sample 1 ever changes its format, the app names the missing columns instead of crashing.
5. **Fallback:** if any required file can't be downloaded or fails the check, the whole mode switches to a small snapshot bundled in [`fallback_data/`](fallback_data/README.md) (fuel: 60 stations, 12 per department, with all their daily history), with a red banner saying so. Live and snapshot data are never mixed, and live data is retried every few minutes.

The code keeps logic out of the UI: `dashboard/` holds plain, tested functions (loading, validation, KPIs, movers, quality), and `app_pages/` only arranges them on screen.

```
app.py                 sidebar, banners, navigation
app_pages/             one file per page
dashboard/             fetch, contract, loaders, fuel, fuel_views, filters, transforms, quality, charts, export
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

- **Fuel prices:** official open data from the French Ministry of the Economy (*Prix des carburants en France, flux quotidien*), reused under the [Licence Ouverte / Open Licence v2.0](https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf). Every fuel page names the source, the licence and the publisher's last-update date. The data describes stations, not people.
- **Books:** books.toscrape.com, a public sandbox built for scraping practice. Sample 1 checks `robots.txt` on every run, sends an honest User-Agent, keeps requests slow, and runs once a day.
- **Simulated data is always labelled**, on screen and in downloaded files. It's never mixed with or presented as real data.
- **Gaps are never filled in.** Empty fields are shown as empty, with the reason when it's known (for example: out-of-stock fuel rows have no price; the books site doesn't publish brands).

---

## Hire me for this

I build Python data pipelines (scraping, cleaning, delivery to CSV, Google Sheets or an API) and dashboards on top of them.

**Contact / hire me:** [github.com/YashL-495107](https://github.com/YashL-495107) <!-- TODO: Upwork/Fiverr link -->
