import os
import requests
from datetime import datetime, timezone

# ==========================================
# CHARTINO MARKET | NOBITEX
# ==========================================

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHANNEL_ID = os.getenv("CHANNEL_ID")

API_URL = "https://apiv2.nobitex.ir/market/stats"

COINS = [
    ("بیت کوین", ["btc"]),
    ("اتریوم", ["eth"]),
    ("تتر", ["usdt"]),
    ("سولانا", ["sol"]),
    ("نات کوین", ["not"]),
    ("داگز", ["dogs"]),
    ("کتیزن", ["cati"]),
    ("ایکس امپایر", ["x", "xempire"]),
]


def get_prices():
    response = requests.get(API_URL, timeout=25)
    response.raise_for_status()

    data = response.json()

    if data.get("status") != "ok":
        raise Exception("خطا در دریافت اطلاعات نوبیتکس")

    return data.get("stats", {})


def find_price(stats, symbols, currency):
    for symbol in symbols:
        key = f"{symbol}-{currency}"

        if key in stats:
            price = stats[key].get("latest")

            if price is not None:
                return float(price)

    return None


def format_price(price):
    if price is None:
        return "ناموجود"

    return f"{price:,.0f}"


def build_report():
    stats = get_prices()

    now = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M UTC"
    )

    rows = []

    for name, symbols in COINS:

        rial_price = find_price(stats, symbols, "rls")
        dollar_price = find_price(stats, symbols, "usdt")

        # Nobitex rial price -> toman
        toman_price = (
            rial_price / 10
            if rial_price is not None
            else None
        )

        dollar_text = (
            "$" + format_price(dollar_price)
            if dollar_price is not None
            else "ناموجود"
        )

        toman_text = (
            format_price(toman_price) + " تومان"
            if toman_price is not None
            else "ناموجود"
        )

        rows.append(
            f"‏{name} | {dollar_text} | {toman_text}"
        )

    report = [
        "📊 <b>CHARTINO MARKET</b>",
        "",
        "💰 <b>جدول قیمت ارزهای دیجیتال</b>",
        "━━━━━━━━━━━━━━━━━━━━",
        f"🕒 {now}",
        "",
        "‏<b>نام ارز | قیمت دلاری | قیمت تومانی</b>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    report.extend(rows)

    report += [
        "",
        "━━━━━━━━━━━━━━━━━━━━",
        "📡 منبع اطلاعات: صرافی نوبیتکس",
        "🔄 به‌روزرسانی: هر 1 ساعت",
        "",
        "CHARTINO MARKET"
    ]

    return "\n".join(report)


def send_to_telegram(message):

    if not BOT_TOKEN or not CHANNEL_ID:
        raise Exception(
            "BOT_TOKEN یا CHANNEL_ID تنظیم نشده است"
        )

    url = (
        f"https://api.telegram.org/"
        f"bot{BOT_TOKEN}/sendMessage"
    )

    response = requests.post(
        url,
        data={
            "chat_id": CHANNEL_ID,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        },
        timeout=25
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise Exception(result)

    print("گزارش با موفقیت ارسال شد")


if __name__ == "__main__":

    report = build_report()

    print(report)

    send_to_telegram(report)