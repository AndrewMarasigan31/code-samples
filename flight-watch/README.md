# flight-watch

Every morning: checks Manila -> Taipei and Manila -> Ho Chi Minh City round trips
(every Thursday-Monday, May-July 2027) on Google Flights and sends the cheapest
of each to Telegram. Flags anything under P9,000.

Change routes, months or target: edit the top of `watch.py`.

## One-time setup

1. In Telegram, message @BotFather, send `/newbot`, pick a name. Copy the token.
2. Send your new bot any message ("hi").
3. Create `.env` in this folder:
   ```
   TELEGRAM_BOT_TOKEN=<token>
   TELEGRAM_CHAT_ID=<id>
   ```
   Get the id: open `https://api.telegram.org/bot<token>/getUpdates` in a browser,
   copy the number after `"chat":{"id":`.
4. Test: `.venv/bin/python watch.py`
5. Turn on the daily 9am run:
   `cp com.andrew.flight-watch.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.andrew.flight-watch.plist`

Turn off: `launchctl unload ~/Library/LaunchAgents/com.andrew.flight-watch.plist`

## Limits

- Runs only when the Mac is on. If asleep at 9am, it runs when it wakes.
- Uses fast-flights, an unofficial Google Flights reader. It sees fewer fares than
  the website (tested 22 Nov 2026: P11,566 vs P9,274 on the site), so treat it
  as a trend alert and open the link to check. If Google changes its page, it
  may stop working; the log is `run.log`.
- Prices exclude checked bags.
