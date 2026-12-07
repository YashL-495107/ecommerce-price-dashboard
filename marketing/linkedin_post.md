# LinkedIn post

A dashboard is only useful if you can act on it, and only safe to act on if you can trust it.

**Problem**
My data pipeline (portfolio sample 1) downloads the official French fuel price file every morning: real prices from thousands of stations, published as open data. A folder of daily files doesn't tell anyone where prices dropped this week, which stations ran out of a fuel, or whether yesterday's file was even published.

**Approach**
I built a Streamlit dashboard that reads the pipeline's files straight from GitHub:
• 4,408 station prices at 1,151 stations in 5 departments, with 31 days of history
• Median price per fuel (never an average across fuels: Gazole and E85 are different products)
• Biggest drops and rises over N days, with the pipeline's anomaly flag when a move looks like a short spike
• Fuel outages, split into those that started in the last 30 days and older ones
• A station map coloured by price, and a data-quality page with every check and every skipped day
• The source, licence and publisher's update date on every page
• If GitHub is unreachable, it switches to a bundled snapshot and says so; live and snapshot data are never mixed
• 131 tests; CI runs ruff and pytest on Python 3.11 and 3.13

One honest detail: in the 7-day view, the biggest "drop" was a station whose E10 price went from €1.921 to €2.921 for two days and back. The pipeline had flagged it, so the dashboard shows that flag next to the row instead of presenting it as a real price cut.

**Result**
A live dashboard that refreshes itself after each daily run, with no redeploy. In local tests the fuel data (31 daily files) loads in about 2–3 seconds cold.

Live demo: https://ecommerce-price-dashboard.streamlit.app/
Code: https://github.com/YashL-495107/ecommerce-price-dashboard

If you have data that should be answering questions and isn't, I'd be glad to talk.

#Python #DataEngineering #Streamlit #OpenData #DataQuality
