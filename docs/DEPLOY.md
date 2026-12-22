# Deploy to Streamlit Community Cloud

Live app: https://ecommerce-price-dashboard.streamlit.app/

About 10 minutes, free. You need the GitHub account that owns this repo.

## 0. Before you start

- The code must be on the branch you deploy from. Deploy from **`main`** once the pull request
  from `claude/nifty-einstein-fsb50s` is merged.
- The repo is public, and the app needs no secrets: it reads sample 1's public raw files.

## 1. Sign in

1. Open **https://share.streamlit.io**.
2. Click **Continue with GitHub** and approve the access Streamlit asks for.
   (First time only: Streamlit may ask you to confirm your email and accept the terms.)

## 2. Create the app

1. Top right, click **Create app**.
2. Choose **Deploy a public app from GitHub** (labelled "Yup, I have an app" on some versions).
3. Fill in the form:

   | Field | Value |
   |---|---|
   | Repository | `YashL-495107/ecommerce-price-dashboard` |
   | Branch | `main` |
   | Main file path | `app.py` |
   | App URL (optional) | e.g. `book-price-dashboard` → `https://book-price-dashboard.streamlit.app` |

4. Click **Advanced settings**:
   - **Python version: 3.13**. CI tests 3.11 and 3.13; pandas 3 needs at least 3.11.
   - **Secrets:** leave empty.
   - Click **Save**.
5. Click **Deploy**. The first build installs `requirements.txt` and takes 2–4 minutes.
   You can watch it in the log panel on the right.

## 3. Check that it reads live data from sample 1

1. **No red banner.** If you see "Live data unavailable", the app is on the bundled snapshot.
   Open "Why live data couldn't be used" to see which file failed and why.
2. **The date matches sample 1's latest fuel run.** The app opens in **Fuel prices – France
   (real, daily)**. Open, in a new tab:
   https://raw.githubusercontent.com/YashL-495107/e-commerce-scraper/main/reports/fuel/latest.json
   Compare its `"run_date"` with the sidebar line
   **"Prices for YYYY-MM-DD (official daily file), downloaded … ago"**. They must be the same
   date (normally yesterday: the file covers the previous day).
3. **The numbers match.** On **Data quality**, "Rows in the file (all France)" must equal
   `rows_scraped` and "Rows kept" must equal `rows_in_scope` in that JSON. The source line at
   the bottom of every fuel page must show the same `source.last_modified` date.
4. **The logs show live fetches.** Bottom right of the app, click **Manage app** to open the
   logs. You should see lines like
   `fetched https://raw.githubusercontent.com/YashL-495107/e-commerce-scraper/main/data/fuel/latest.csv`
   and one line per daily history file.
5. **The other modes still work.** Switch to **Books (sandbox)**: the sidebar shows
   "Data as of …" and matches `reports/latest.json`. Switch to **Simulated demo**: the yellow
   "SIMULATED DATA" banner must appear on every page.

## 4. Check the daily refresh (next day)

Sample 1's job runs at 06:17 UTC; GitHub sometimes starts scheduled jobs 10–30 minutes late.
After its commit lands, the app shows the new date **within an hour** (the cache time) with no
redeploy. If the official fuel file for yesterday isn't published yet, sample 1 records the day
as **SKIPPED** (yellow on the Data quality page) and retries it the next morning; that's normal.
The app only warns "Data may be out of date" when the newest fuel file is more than 2 days old. To see it immediately, click **Refresh data** in the sidebar.

## 5. Afterwards

- Put the app URL in `README.md` (the "Live demo" line) and in the `marketing/` files.
- Free apps go to sleep after a period without visitors. The first visitor then sees a
  "wake up" button and waits a short while. Opening the app yourself before sending a link
  avoids that.
- Code changes pushed to `main` redeploy automatically.

## If something goes wrong

| Symptom | Likely cause | Fix |
|---|---|---|
| Build fails on install | Python version below 3.11 | Manage app → Settings → set Python 3.13 (you may need to delete and redeploy the app to change it) |
| "Live data unavailable" banner | GitHub raw files unreachable or sample 1 changed its columns | Open the banner's details; it names the file and missing columns |
| Old date, no banner | Cache (up to 1 h) or sample 1's run hasn't committed yet | Click **Refresh data**; check sample 1's Actions tab |
