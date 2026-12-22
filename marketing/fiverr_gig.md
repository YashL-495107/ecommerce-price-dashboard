# Fiverr gig

## Title
I will build a Python dashboard for your price, open or scraped data

## Packages

Price ranges are suggestions; set the final prices yourself.

| | Basic | Standard | Premium |
|---|---|---|---|
| **Name** | Snapshot dashboard | Live dashboard | Pipeline + dashboard |
| **Suggested price** | $60–120 | $150–300 | $350–700 |
| **Data source** | 1 file you provide (CSV/Excel/Google Sheet) | 1 live source that updates (Sheet, CSV URL, API, database export) | A scraper or pipeline built for you + the dashboard |
| **Pages** | Up to 3 (KPIs, charts, table) | Up to 6, with filters across pages | Up to 6, with filters across pages |
| **Data-quality page** | – | Yes: checks, empty fields, run history | Yes, plus checks built into the pipeline |
| **Auto refresh** | – | Yes, from your source | Yes, daily scheduled runs (GitHub Actions) |
| **Fallback if the source is down** | – | Yes, with a warning banner | Yes, with a warning banner |
| **CSV/Excel export** | Yes | Yes | Yes |
| **Hosting** | Run locally (instructions included) | Deployed on Streamlit Community Cloud | Deployed on Streamlit Community Cloud |
| **Tests + source code** | Source code | Source code + tests | Source code + tests + CI |
| **Delivery** | 3 days | 5 days | 10 days |
| **Revisions** | 1 | 2 | 3 |

## Description

Raw data doesn't help you until it answers a question: what changed, what's unavailable, where are prices moving, and can you trust the numbers?

I build Python dashboards (Streamlit) that answer those questions every morning, on your own data. AI helps me build fast; my job is making sure the last 20% is right: the numbers are checked, gaps are shown honestly instead of filled in, and the dashboard keeps working when a source has a bad day.

**What you get:**
- Clean KPIs and charts business owners actually read
- Filters that apply across every page
- A data-quality page, so you know when to trust the numbers
- CSV export that opens cleanly in Excel
- Clear handover: source code, run instructions, a short walkthrough video

**See a live example:** https://ecommerce-price-dashboard.streamlit.app/ (real, daily fuel prices from French open data: 4,408 station prices, 31 days of history, price movement, outages, a station map and a data-quality page)

Please message me before ordering with: where your data lives, how often it updates, and the 2–3 decisions you want the dashboard to help with.

## FAQs

**Can you work with my data if it's messy?**
Yes. I check it first and tell you what's missing or inconsistent. I never fill gaps with made-up values; anything the source doesn't provide is shown as empty, with an explanation.

**Do I need to pay for hosting?**
No. Streamlit Community Cloud is free for public apps. Free apps sleep after a period without visitors and take a few seconds to wake. If your data is private, we'll pick a private option together (extra cost depends on the host).

**What if my website or data source changes?**
The dashboard checks the expected columns on every load. If something breaks, it tells you exactly which fields are missing and falls back to the last good data, instead of crashing. Ongoing maintenance is available as a monthly add-on.
