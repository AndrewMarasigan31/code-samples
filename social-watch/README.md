# social-watch

A small social-listening scraper: give it keywords, it pulls matching public
posts, dedupes and tags them, and stores them in SQLite (CSV/JSON export on a
flag). Built to run unattended.

## How it works

1. **Fetch** — for each keyword, page through a public source (here Hacker
   News' open Algolia API: no key, reliable) with a real User-Agent, a polite
   pause between pages, and exponential backoff + retry on `429/5xx`.
2. **Normalise** — every post becomes one `Post` (id, source, author, title,
   body, url, score, comments, created time, matched keyword), so new sources
   plug in by writing one `fetch_*` function that returns the same shape.
3. **Dedupe** — within a run by id; across runs by a `PRIMARY KEY` on the id
   plus `INSERT OR IGNORE`, so re-running only adds genuinely new posts.
4. **Tag** — records which keyword(s) matched (a post that hits two keywords
   keeps both tags).
5. **Store / export** — SQLite by default; `--export csv|json` dumps it. Swap
   `Store` for psycopg2 to write Postgres; nothing else changes.
6. **Run summary** — prints `collected / new / already-seen`. For unattended
   runs, wire a Telegram/Slack ping there (see `../flight-watch` for that
   pattern).

## Run

```bash
pip install -r requirements.txt
python3 social_watch.py --keywords airpods "sony wh-1000" bose --pages 2
python3 social_watch.py --export csv
python3 social_watch.py --selftest     # built-in checks, no network
```

## Notes on sources

Public data only — open endpoints, a real User-Agent, self-rate-limited.

- **Hacker News** (used here): open API, no key.
- **Reddit**: the public `.json` endpoints now return `403` unauthenticated, so
  production use needs Reddit's free OAuth app (register once, no paid tier) or
  parsing `old.reddit.com`. The pagination/dedupe/store here is unchanged once
  you have the rows.
- **RSS / news**: parse the feed into the same `Post` shape and reuse the rest.

FOSS first: `requests` plus the standard library. Nothing here needs a paid API.
