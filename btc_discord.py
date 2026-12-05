"""
BTC price bot for Discord, built to run on a schedule (GitHub Actions).

Usage:
  python btc_discord.py daily   -> sends the daily summary
  python btc_discord.py alert   -> checks thresholds / sudden moves, alerts only if needed

Requires env var DISCORD_WEBHOOK_URL.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

# ---------- Settings (edit these) ----------
CURRENCY = "usd"          # usd, eur, ron ...
ALERT_ABOVE = 80000      # alert when price rises above this (None to disable)
ALERT_BELOW = 41000       # alert when price falls below this (None to disable)
MOVE_ALERT_PERCENT = 3.0  # alert if price moved this % since the previous check (None to disable)
# -------------------------------------------

WEBHOOK = os.environ["DISCORD_WEBHOOK_URL"]
STATE_FILE = Path("state.json")
API_URL = "https://api.coingecko.com/api/v3/coins/markets"
CUR = CURRENCY.upper()


def get_btc():
    r = requests.get(API_URL, params={"vs_currency": CURRENCY, "ids": "bitcoin"}, timeout=20)
    r.raise_for_status()
    return r.json()[0]


def send(text):
    requests.post(WEBHOOK, json={"content": text}, timeout=20).raise_for_status()


def fmt(n):
    return f"{n:,.2f}"


def daily(d):
    send(
        f"📊 **BTC daily update** ({datetime.now(timezone.utc):%Y-%m-%d})\n"
        f"Price: **{fmt(d['current_price'])} {CUR}**\n"
        f"24h change: {d['price_change_percentage_24h']:+.2f}%\n"
        f"24h high / low: {fmt(d['high_24h'])} / {fmt(d['low_24h'])} {CUR}\n"
        f"All-time high: {fmt(d['ath'])} {CUR} ({d['ath_change_percentage']:.1f}% from ATH)\n"
        f"Market cap: {d['market_cap']:,} {CUR}"
    )


def alert(d):
    price = d["current_price"]
    try:
        state = json.loads(STATE_FILE.read_text())
    except Exception:
        state = {}

    above_sent = state.get("above_sent", False)
    below_sent = state.get("below_sent", False)
    last_price = state.get("last_price")

    if ALERT_ABOVE is not None:
        if price >= ALERT_ABOVE and not above_sent:
            send(f"🚀 BTC is above {fmt(ALERT_ABOVE)} {CUR}: now **{fmt(price)}**")
            above_sent = True
        elif price < ALERT_ABOVE:
            above_sent = False

    if ALERT_BELOW is not None:
        if price <= ALERT_BELOW and not below_sent:
            send(f"🔻 BTC is below {fmt(ALERT_BELOW)} {CUR}: now **{fmt(price)}**")
            below_sent = True
        elif price > ALERT_BELOW:
            below_sent = False

    if MOVE_ALERT_PERCENT is not None and last_price:
        change = (price - last_price) / last_price * 100
        if abs(change) >= MOVE_ALERT_PERCENT:
            send(f"⚡ BTC moved {change:+.2f}% since last check: now **{fmt(price)} {CUR}**")

    STATE_FILE.write_text(
        json.dumps({"above_sent": above_sent, "below_sent": below_sent, "last_price": price})
    )


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "daily"
    data = get_btc()
    if mode == "daily":
        daily(data)
    elif mode == "alert":
        alert(data)
    else:
        sys.exit("Use: daily | alert")
