#!/usr/bin/env python3
"""Chartino Market: hourly prices from Nobitex public market stats only."""
import os
import html
import requests
from datetime import datetime, timezone

STATS_URL = "https://apiv2.nobitex.ir/market/stats"
TIMEOUT = 25

# Display name, accepted Nobitex market base-currency symbols.
COINS = [
    ("بیت‌کوین", ["btc"]),
    
    ("اتریوم", ["eth"]),
    
    ("تتر", ["usdt"]),
    
    ("سولانا", ["sol"]),
    
    ("نات‌کوین", ["not"]),
   
     ("داگز", ["dogs"]),
   
     ("کتیزن", ["cati"]),
    
    ("ایکس امپایر", ["x", "xempire"]),
]

def get_nobitex_stats():
    response = requests.get(
        STATS_URL,
        timeout=TIMEOUT,
        headers={"User-Agent": "ChartinoMarket/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "ok":
        raise RuntimeError(f"Nobitex API returned unexpected status: {payload.get('status')}")
    return payload.get("stats", {})

def find_price(stats, bases, quote):
    # Nobitex market-stat keys use base-quote format, e.g. btc-rls or btc-usdt.
    for base in bases:
        item = stats.get(f"{base}-{quote}")
        if item and item.get("latest") is not None:
            try:
                return float(item["latest"])
            except (TypeError, ValueError):
                pass
    return None

def fmt(value):
    if value is None:
        return "موجود نیست"
    return f"{value:,.0f}" if value >= 1 else f"{value:,.8f}".rstrip("0").rstrip(".")

def build_report():
    stats = get_nobitex_stats()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    # All values below are taken directly from Nobitex. No external price source
    # and no estimated conversion between rial and dollar are used.
    lines = [
        "📊 <b>قیمت‌های Chartino Market</b>",
        f"🕒 {now}",
        "",
        "‏<b>ارز　　　　　 قیمت ریالی　　　　 قیمت دلاری</b>",
    ]
    for name, bases in COINS:
        rial = find_price(stats, bases, "rls")
        dollar = find_price(stats, bases, "usdt")
        lines.append(
            "‏" + html.escape(name)
            + "　 |  " + f"<code>{fmt(rial)}</code>"
            + "　 |  " + f"<code>{fmt(dollar)}</code>"
        )

    lines += [
        "",
        "منبع تمام قیمت‌ها: API عمومی نوبیتکس",
        "قیمت‌ها از آخرین معامله هر بازار گرفته شده‌اند.",
        "اگر جفت‌ارزی در پاسخ بازار نوبیتکس موجود نباشد، «موجود نیست» نمایش داده می‌شود.",
    ]
    return "\n".join(lines)

def send_telegram(message):
    token = os.environ.get("BOT_TOKEN")
    channel_id = os.environ.get("CHANNEL_ID")
    if not token or not channel_id:
        raise RuntimeError("GitHub Secrets BOT_TOKEN and CHANNEL_ID are required.")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    response = requests.post(
        url,
        data={
            "chat_id": channel_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")

if __name__ == "__main__":
    report = build_report()
    print(report)
    send_telegram(report)
    print("Chartino Market price report sent.")