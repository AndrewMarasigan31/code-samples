#!/usr/bin/env python3
"""social_watch — scrape public posts that mention your keywords, and track them.

Small, dependency-light social listening: for each keyword you give it, it pulls
matching public posts, dedupes them, tags which keyword matched, and stores the
result in SQLite. CSV/JSON export is one flag away, and it's built to run
unattended (retries, backoff, a run summary you can wire to an alert).

Source here is Hacker News via its open Algolia API (public, no key, reliable) —
a stand-in for the "forums / news" sources. It's written so adding another
source is just another `fetch_*` function:
  - Reddit: the public .json endpoints now 403 unauthenticated, so production
    use needs their free OAuth app (register once, no paid tier) or old.reddit
    HTML. The pagination/dedupe/store below is identical once you have the rows.
  - RSS / news: parse the feed (feedparser or stdlib xml) into the same Post shape.

Public data only. Sends a real User-Agent, rate-limits itself, and only touches
open endpoints.

Example:
    python3 social_watch.py --keywords airpods "sony wh-1000" bose --pages 2
    python3 social_watch.py --export csv
    python3 social_watch.py --selftest

Stack: Python 3, requests, stdlib (sqlite3, csv, json, argparse, logging).
Swap SQLite for Postgres by pointing `Store` at psycopg2; nothing else changes.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sqlite3
import time
from dataclasses import dataclass, asdict
from pathlib import Path

import requests

UA = "social-watch/1.0 (public research)"
HN_API = "https://hn.algolia.com/api/v1/search_by_date"
HN_ITEM = "https://news.ycombinator.com/item?id="
DB_PATH = Path(__file__).parent / "posts.db"
PAGE_PAUSE = 1.0        # polite pause between pages
MAX_RETRIES = 4

log = logging.getLogger("social_watch")


@dataclass
class Post:
    id: str            # source-prefixed id, the dedupe key, e.g. hn_38745213
    source: str
    author: str
    title: str
    body: str
    url: str
    score: int
    num_comments: int
    created_utc: int
    matched: str       # which keyword(s) this post matched


def fetch_hn(keyword: str, page: int, session: requests.Session) -> tuple[list[dict], int]:
    """One page of HN stories matching a keyword, with retry + backoff."""
    params = {"query": keyword, "tags": "story", "hitsPerPage": 100, "page": page}
    for attempt in range(1, MAX_RETRIES + 1):
        resp = session.get(HN_API, params=params, timeout=30)
        if resp.status_code == 200:
            d = resp.json()
            return d["hits"], d.get("nbPages", 1)
        if resp.status_code in (429, 500, 502, 503):
            wait = min(60, 2 ** attempt)
            log.warning("HN %s, retry %d/%d in %ds", resp.status_code, attempt, MAX_RETRIES, wait)
            time.sleep(wait)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"HN '{keyword}': gave up after {MAX_RETRIES} retries")


def to_post(hit: dict, keyword: str) -> Post:
    return Post(
        id=f"hn_{hit['objectID']}", source="hackernews",
        author=hit.get("author") or "", title=hit.get("title") or "",
        body=(hit.get("story_text") or "")[:4000],
        url=hit.get("url") or (HN_ITEM + str(hit["objectID"])),
        score=int(hit.get("points") or 0), num_comments=int(hit.get("num_comments") or 0),
        created_utc=int(hit.get("created_at_i") or 0), matched=keyword,
    )


def scrape(keywords: list[str], pages: int) -> list[Post]:
    seen: dict[str, Post] = {}   # in-run dedupe; a post matching 2 keywords keeps both tags
    with requests.Session() as s:
        s.headers["User-Agent"] = UA
        for kw in keywords:
            kept = 0
            npages = pages
            for page in range(pages):
                hits, nb = fetch_hn(kw, page, s)
                npages = min(pages, nb)
                for h in hits:
                    p = to_post(h, kw)
                    if p.id in seen:
                        tags = set(seen[p.id].matched.split(",")) | {kw}
                        seen[p.id].matched = ",".join(sorted(tags))
                    else:
                        seen[p.id] = p
                        kept += 1
                if page + 1 >= nb:
                    break
                time.sleep(PAGE_PAUSE)
            log.info("'%s': %d posts across %d page(s)", kw, kept, npages)
    return list(seen.values())


class Store:
    """SQLite store. Dedupe = PRIMARY KEY on the post id + INSERT OR IGNORE."""
    def __init__(self, path: Path = DB_PATH):
        self.con = sqlite3.connect(path)
        self.con.execute("""create table if not exists posts(
            id text primary key, source text, author text, title text, body text,
            url text, score int, num_comments int, created_utc int, matched text)""")

    def upsert(self, posts: list[Post]) -> int:
        cur = self.con.executemany(
            """insert or ignore into posts values
               (:id,:source,:author,:title,:body,:url,:score,:num_comments,:created_utc,:matched)""",
            [asdict(p) for p in posts])
        self.con.commit()
        return cur.rowcount   # new rows only

    def all_rows(self) -> list[dict]:
        self.con.row_factory = sqlite3.Row
        return [dict(r) for r in self.con.execute("select * from posts order by created_utc desc")]


def export(rows: list[dict], fmt: str) -> Path:
    out = Path(__file__).parent / f"posts.{fmt}"
    if fmt == "json":
        out.write_text(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        with out.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [])
            w.writeheader(); w.writerows(rows)
    return out


def selftest():
    hit = {"objectID": "1", "title": "Sony is great", "author": "u", "points": 5,
           "num_comments": 2, "created_at_i": 3, "url": None, "story_text": None}
    p = to_post(hit, "sony")
    assert p.id == "hn_1" and p.matched == "sony" and p.url.endswith("id=1")
    s = Store(Path(":memory:"))
    assert s.upsert([p]) == 1 and s.upsert([p]) == 0   # second insert deduped
    assert len(s.all_rows()) == 1
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--keywords", nargs="+", default=[], help="track posts mentioning any of these")
    ap.add_argument("--pages", type=int, default=2, help="pages of up to 100 per keyword")
    ap.add_argument("--export", choices=["csv", "json"], help="dump the DB and exit")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if a.selftest:
        return selftest()
    store = Store()
    if a.export:
        print(f"exported {export(store.all_rows(), a.export)}")
        return
    if not a.keywords:
        ap.error("give --keywords (or --export / --selftest)")

    posts = scrape(a.keywords, a.pages)
    new = store.upsert(posts)
    # Run summary = the health check. For unattended runs, ping Telegram/Slack here
    # (see ../flight-watch/watch.py for the alert pattern).
    print(f"collected {len(posts)} matching posts, {new} new, {len(posts) - new} already seen")


if __name__ == "__main__":
    main()
