# Code samples — Andrew Marasigan

A few small scrapers and pipelines, FOSS-first, built to run unattended. Each
folder has its own README with a short "how it works".

## [social-watch](social-watch/) — social listening scraper
Give it keywords, it pulls matching public posts (Hacker News' open API here,
with Reddit/RSS as documented drop-ins), dedupes and tags them, and stores them
in SQLite with CSV/JSON export. Pagination, retry/backoff, rate-limiting, and a
run summary for unattended runs. `requests` + stdlib.

## [flight-watch](flight-watch/) — scheduled price scraper + alerts
Scrapes flight prices for set routes once a day, and pings Telegram when one
drops below a target. Runs on its own via a launchd job (`.plist` included),
polite rate-limiting, credentials read from `.env` at runtime (never in code).

## Tova — Next.js + PostgreSQL pipeline (live)
A crypto portfolio tracker: polls live prices every two minutes, stores holdings
and P&L in **PostgreSQL**, updates without a page refresh. Built end to end
(DB, auth, the live price integration, charts).
- Live: https://tovacrypto.vercel.app/

## Stack across these
Python (requests, BeautifulSoup, Playwright), SQL / PostgreSQL, SQLite, DuckDB,
Git, Linux, cron / launchd / AWS Lambda, Docker, Apify and LLM APIs (Claude /
OpenAI) for tagging where they earn their keep.

Public data only, and I respect each site's terms and robots rules.
