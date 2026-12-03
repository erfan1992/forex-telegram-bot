#!/usr/bin/env python3
"""Hourly Chartino Market crypto report.

Uses CoinGecko public market data for USD prices/24h changes/volume and
Nobitex public USDT/IRT order book for an indicative Toman conversion.
No exchange API key, trading permission, or withdrawal permission is used.
"""
import os
import html
import requests
from datetime import datetime, timezone

COINS = [
    ("bitcoin", "BTC"),
    ("ethereum", "ETH"),
    ("tether", "USDT"),
    ("solana", "SOL"),
    ("notcoin", "NOT"),
    ("dogs-2", "DOGS"),
    ("catizen", "CATI"),
    ("x-empire", "X"),
]
CG_URL = "https://api.coingecko.com/api/v3/coins/markets"
NOBITEX_BOOK = "https://apiv2.nobitex.ir/v3/orderbook/USDTIRT"
TELEGRAM_URL = "https://api.telegram.org/bot{}/sendMessage"
TIMEOUT = 20


def get_json(url, params=None):
    response = requests.get(url, params=params, timeout=TIMEOUT,
                            headers={"User-Agent": "ChartinoMarket/1.0"})
    response.raise_for_status()
    return response.json()


def get_toman_per_usdt():
    """Return indicative toman price from Nobitex USDT/IRT order book."""
    try:
        data = get_json(NOBITEX_BOOK)
        if data.get("status") != "ok":
            return None
        asks = data.get("asks") or []
        bids = data.get("bids") or []
        # The public orderbook price is in rial; divide by 10 for toman.
        candidates = []
        if asks:
            candidates.append(float(asks[0][0]) / 10)
        if bids:
            candidates.append(float(bids[0][0]) / 10)
        if candidates:
            return sum(candidates) / len(candidates)
        last = data.get("lastTradePrice")
        return float(last) / 10 if last else None
    except Exception as exc:
        print("Nobitex USDT/IRT unavailable:", exc)
        return None


def get_market_data():
    ids = ",".join(item[0] for item in COINS)
    data = get_json(
        CG_URL,
        params={
            "vs_currency": "usd",
            "ids": ids,
            "order": "market_cap_desc",
            "per_page": 100,
            "page": 1,
            "sparkline": "false",
            "price_change_percentage": "24h",
        },
    )
    return {item["id"]: item for item in data}


def fmt_money(value, currency="$"):
    if value is None:
        return "ناموجود"
    return f"{currency}{value:,.6f}" if value < 1 else f"{currency}{value:,.2f}"


def build_report():
    market = get_market_data()
    toman_rate = get_toman_per_usdt()
    rows = []
    for coin_id, symbol in COINS:
        item = market.get(coin_id)
        if not item:
            rows.append({
                "symbol": symbol, "usd": None, "toman": None,
                "change": None, "volume": None
            })
            continue
        price = item.get("current_price")
        change = item.get("price_change_percentage_24h")
        volume = item.get("total_volume")
        rows.append({
            "symbol": symbol,
            "usd": price,
            "toman": price * toman_rate if price is not None and toman_rate else None,
            "change": change,
            "volume": volume,
        })

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "📊 <b>گزارش ساعتی Chartino Market</b>",
        f"🕒 {now}",
        "",
        "💱 <b>قیمت‌ها و تغییرات ۲۴ ساعته</b>",
        "<pre>ارز    دلار          تومان          تغییر</pre>",
    ]
    for row in rows:
        usd = fmt_money(row["usd"])
        toman = fmt_money(row["toman"], "")
        change = "ناموجود" if row["change"] is None else f'{row["change"]:+.2f}%'
        lines.append(
            f'<code>{html.escape(row["symbol"]):5} {usd:>12} {toman:>14} {change:>9}</code>'
        )

    available = [r for r in rows if r["change"] is not None]
    if available:
        gain = max(available, key=lambda x: x["change"])
        loss = min(available, key=lambda x: x["change"])
        volume = max(
            (r for r in available if r["volume"] is not None),
            key=lambda x: x["volume"],
            default=None,
        )
        lines += ["", "🏆 <b>رتبه‌بندی بازار</b>"]
        lines.append(
            f'🟢 بیشترین رشد: {gain["symbol"]} ({gain["change"]:+.2f}٪)'
        )
        lines.append(
            f'🔴 بیشترین افت: {loss["symbol"]} ({loss["change"]:+.2f}٪)'
        )
        if volume:
            lines.append(
                f'📊 بیشترین حجم معاملات ۲۴ساعته: {volume["symbol"]} '
                f'(${volume["volume"]:,.0f})'
            )
    else:
        lines += ["", "⚠️ داده بازار در دسترس نیست؛ رتبه‌بندی انجام نشد."]

    lines += [
        "",
        "ℹ️ قیمت دلاری و تغییرات/حجم از CoinGecko است.",
        "ℹ️ تبدیل تومان بر پایه نرخ تقریبی USDT/IRT نوبیتکس است.",
        "ℹ️ حجم معاملات، حجم کل خریدوفروش است و به‌معنی حجم فروش خالص نیست.",
        "ℹ️ اگر داده یک ارز در منبع موجود نباشد، ناموجود نمایش داده می‌شود.",
    ]
    return "\n".join(lines)


def send_telegram(text):
    token = os.environ.get("BOT_TOKEN")
    chat_id = os.environ.get("CHANNEL_ID")
    if not token or not chat_id:
        raise RuntimeError("GitHub Secrets BOT_TOKEN and CHANNEL_ID are required.")
    response = requests.post(
        TELEGRAM_URL.format(token),
        data={
            "chat_id": chat_id,
            "text": text,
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
    print("Report sent successfully.")