# LinkedIn post

Scraped data is only useful if you can act on it, and only safe to act on if you can trust it.

**Problem**
I already had a scraper (portfolio sample 1) collecting book prices and stock every day. But a folder of CSVs doesn't tell a shop owner what changed overnight, what went out of stock, or whether today's scrape quietly broke.

**Approach**
I built a Streamlit dashboard that reads the scraper's published files straight from GitHub:
• Six pages: overview KPIs, price movement, stock alerts, categories, data quality, and CSV download
• Every file is checked against a data contract on load. If a column goes missing, the app names it instead of crashing
• If GitHub is unreachable, it switches to a bundled snapshot and says so with a banner
• Logic lives in plain Python functions with 79 tests; CI runs ruff and pytest on Python 3.11 and 3.13

One honest detail: the source (books.toscrape.com) is a practice site whose prices never change. So the real-data view shows "0 price changes" and explains why. To demo price movement, there's a separate simulated mode, labelled on every page and in every download.

**Result**
A live dashboard that refreshes itself after each daily scrape, with no redeploy. In local tests it loads in about 3 seconds cold and about 1 second from cache. Its data-quality page shows the checks behind every number.

Live demo: https://ecommerce-price-dashboard.streamlit.app/
Code: https://github.com/YashL-495107/ecommerce-price-dashboard

If you have data that should be answering questions and isn't, I'd be glad to talk.

#Python #DataEngineering #Streamlit #DataQuality #WebScraping
