"""Daily flight price check -> Telegram.

Checks every Thursday->Monday round trip in the window below for each route,
then sends one Telegram message with the cheapest date per route.

Run:   .venv/bin/python watch.py          (real run, sends Telegram)
       .venv/bin/python watch.py --dry    (prints the message, sends nothing)
Setup: .env with TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID (see README.md)
"""
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from fast_flights import FlightQuery, create_query, get_flights

# ponytail: edit these by hand, no config file
ROUTES = {
    "Taipei": "TPE",
    "Ho Chi Minh City": "SGN",
}
ORIGIN = "MNL"
WINDOW = (date(2027, 5, 1), date(2027, 7, 31))
TRIP_NIGHTS = 4          # Thursday -> Monday
TARGET_PHP = 9000        # flag anything under this


def trip_dates(start, end, nights=TRIP_NIGHTS):
    d = start + timedelta(days=(3 - start.weekday()) % 7)  # first Thursday
    while d + timedelta(days=nights) <= end:
        yield d, d + timedelta(days=nights)
        d += timedelta(days=7)


def cheapest(dest, out, back):
    q = create_query(
        flights=[FlightQuery(date=out.isoformat(), from_airport=ORIGIN, to_airport=dest),
                 FlightQuery(date=back.isoformat(), from_airport=dest, to_airport=ORIGIN)],
        trip="round-trip", currency="PHP", language="en",
    )
    flights = [f for f in get_flights(q) if f.price]
    if not flights:
        return None
    best = min(flights, key=lambda f: f.price)
    return {"price": best.price, "airline": ", ".join(best.airlines),
            "stops": len(best.flights) - 1, "out": out, "back": back, "url": q.url()}


def format_message(results):
    """results: {city: best-dict or None}"""
    lines = [f"Flights from Manila, {WINDOW[0]:%b}-{WINDOW[1]:%b %Y}, cheapest Thu-Mon round trip"]
    for city, r in results.items():
        if r is None:
            lines.append(f"\n{city}: no prices found today")
            continue
        flag = "  <-- UNDER TARGET, book it" if r["price"] < TARGET_PHP else ""
        stops = "nonstop" if r["stops"] == 0 else f"{r['stops']} stop"
        lines.append(f"\n{city}: P{r['price']:,}{flag}\n"
                     f"{r['out']:%a %b %d} - {r['back']:%a %b %d}, {r['airline']}, {stops}\n"
                     f"{r['url']}")
    lines.append(f"\nTarget: under P{TARGET_PHP:,}. Prices exclude checked bags.")
    return "\n".join(lines)


def send_telegram(text):
    env = dict(l.split("=", 1) for l in
               (Path(__file__).parent / ".env").read_text().split() if "=" in l)
    data = urllib.parse.urlencode({"chat_id": env["TELEGRAM_CHAT_ID"], "text": text,
                                   "disable_web_page_preview": "true"}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN']}/sendMessage", data, timeout=30)


def main(dry=False):
    results = {}
    for city, code in ROUTES.items():
        found = []
        for out, back in trip_dates(*WINDOW):
            try:
                r = cheapest(code, out, back)
            except Exception as e:  # one bad date shouldn't kill the run
                print(f"{city} {out}: {e}", file=sys.stderr)
                r = None
            if r:
                found.append(r)
            time.sleep(2)  # ponytail: be polite to Google, ~30 requests a day total
        results[city] = min(found, key=lambda r: r["price"]) if found else None
    msg = format_message(results)
    print(msg)
    if not dry:
        send_telegram(msg)


def demo():
    ds = list(trip_dates(date(2027, 5, 1), date(2027, 5, 31)))
    assert ds[0] == (date(2027, 5, 6), date(2027, 5, 10)) and all(o.weekday() == 3 for o, _ in ds)
    assert ds[-1][1] <= date(2027, 5, 31)
    r = {"price": 8500, "airline": "Cebu Pacific", "stops": 0,
         "out": date(2027, 7, 15), "back": date(2027, 7, 19), "url": "u"}
    m = format_message({"Taipei": r, "Hanoi": None})
    assert "UNDER TARGET" in m and "P8,500" in m and "no prices found" in m
    assert "UNDER TARGET" not in format_message({"Taipei": {**r, "price": 12000}})
    print("demo ok")


if __name__ == "__main__":
    if "--demo" in sys.argv:
        demo()
    else:
        main(dry="--dry" in sys.argv)
