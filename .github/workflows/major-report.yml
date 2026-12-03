# -*- coding: utf-8 -*-
"""Chartino Market - Daily MAJOR Intelligence report.

Free/public data sources only. No TinyFish, paid AI API, or API key is used.
The script is intentionally fail-safe: missing data is reported as unavailable,
never replaced with guessed numbers.
"""

import html
import logging
import os
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import requests
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

BINANCE = "https://data-api.binance.vision/api/v3"
COINGECKO = "https://api.coingecko.com/api/v3"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "ChartinoMarket/1.0 (daily market report)"})


def get_json(url: str, params: dict | None = None, timeout: int = 20) -> Any:
    response = SESSION.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def safe_float(value: Any) -> float | None:
    try:
        number = float(value)
        return number if pd.notna(number) else None
    except (TypeError, ValueError):
        return None


def fmt_price(value: float | None) -> str:
    if value is None:
        return "داده در دسترس نیست"
    if abs(value) < 1:
        return f"${value:.6f}"
    return f"${value:,.2f}"


def fmt_pct(value: float | None) -> str:
    return "داده در دسترس نیست" if value is None else f"{value:+.2f}%"


def fetch_binance_ticker(symbol: str) -> dict | None:
    try:
        return get_json(f"{BINANCE}/ticker/24hr", {"symbol": symbol})
    except Exception as exc:
        logging.warning("Binance ticker unavailable for %s: %s", symbol, exc)
        return None


def fetch_klines(symbol: str, interval: str = "4h", limit: int = 120) -> pd.DataFrame | None:
    try:
        rows = get_json(f"{BINANCE}/klines", {"symbol": symbol, "interval": interval, "limit": limit})
        if not rows:
            return None
        columns = ["open_time", "open", "high", "low", "close", "volume", "close_time",
                   "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"]
        df = pd.DataFrame(rows, columns=columns)
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
        # Exclude the currently-forming candle.
        now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        df = df[pd.to_numeric(df["close_time"], errors="coerce") < now_ms]
        return df.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
    except Exception as exc:
        logging.warning("Binance candles unavailable for %s: %s", symbol, exc)
        return None


def fetch_global_data() -> dict | None:
    try:
        payload = get_json(f"{COINGECKO}/global")
        return payload.get("data") or None
    except Exception as exc:
        logging.warning("CoinGecko global endpoint unavailable: %s", exc)
        return None


def fetch_altseason_proxy(btc_30d: float | None) -> tuple[int | None, int | None]:
    """Approximate breadth proxy: top 50 assets outperforming BTC over 30d.

    This is NOT the official BlockchainCenter Altcoin Season Index. It is labelled
    explicitly as a locally calculated proxy to avoid presenting it as official.
    """
    try:
        data = get_json(
            f"{COINGECKO}/coins/markets",
            {"vs_currency": "usd", "order": "market_cap_desc", "per_page": 50,
             "page": 1, "sparkline": "false", "price_change_percentage": "30d"},
        )
        if btc_30d is None or not data:
            return None, None
        values = [safe_float(item.get("price_change_percentage_30d_in_currency")) for item in data
                  if item.get("symbol", "").lower() != "btc"]
        values = [v for v in values if v is not None]
        if not values:
            return None, None
        outperformers = sum(1 for v in values if v > btc_30d)
        score = round(outperformers / len(values) * 100)
        return score, len(values)
    except Exception as exc:
        logging.warning("Altseason proxy unavailable: %s", exc)
        return None, None


def technical_analysis(df: pd.DataFrame | None) -> dict:
    result = {"trend": "داده کافی نیست", "support": None, "resistance": None,
              "ema20": None, "ema50": None, "volume_ratio": None,
              "breakout": "تأیید نشده", "last_close": None}
    if df is None or len(df) < 55:
        return result

    close = df["close"]
    result["last_close"] = float(close.iloc[-1])
    result["ema20"] = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
    result["ema50"] = float(close.ewm(span=50, adjust=False).mean().iloc[-1])
    result["volume_ratio"] = float(df["volume"].iloc[-1] / max(df["volume"].tail(20).iloc[:-1].mean(), 1e-12))

    # Recent confirmed swing levels, using only candles closed before the latest one.
    history = df.iloc[:-1].tail(40).reset_index(drop=True)
    highs, lows = [], []
    for i in range(2, len(history) - 2):
        h = float(history.loc[i, "high"])
        l = float(history.loc[i, "low"])
        if h > history.loc[i-2:i-1, "high"].max() and h > history.loc[i+1:i+2, "high"].max():
            highs.append(h)
        if l < history.loc[i-2:i-1, "low"].min() and l < history.loc[i+1:i+2, "low"].min():
            lows.append(l)
    last = result["last_close"]
    above_emas = last > result["ema20"] > result["ema50"]
    below_emas = last < result["ema20"] < result["ema50"]
    result["trend"] = "صعودی" if above_emas else "نزولی" if below_emas else "خنثی / در حال تغییر"
    result["support"] = max((x for x in lows if x < last), default=None)
    result["resistance"] = min((x for x in highs if x > last), default=None)

    # Breakout only if the most recently closed candle closes beyond prior 20-candle range.
    prev = df.iloc[:-1].tail(20)
    latest = df.iloc[-1]
    prior_high = float(prev["high"].max()) if not prev.empty else None
    prior_low = float(prev["low"].min()) if not prev.empty else None
    if prior_high is not None and float(latest["close"]) > prior_high:
        result["breakout"] = "شکست صعودی با بسته‌شدن کندل؛ بررسی حجم و پولبک لازم است"
    elif prior_low is not None and float(latest["close"]) < prior_low:
        result["breakout"] = "شکست نزولی با بسته‌شدن کندل؛ فشار فروش غالب است"
    return result


def fetch_news() -> list[dict]:
    feeds = [
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://news.google.com/rss/search?q=MAJOR+token+TON+crypto&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=TON+blockchain+crypto&hl=en-US&gl=US&ceid=US:en",
    ]
    found = []
    seen = set()
    for url in feeds:
        try:
            response = SESSION.get(url, timeout=18)
            response.raise_for_status()
            root = ET.fromstring(response.content)
            for item in root.findall(".//item")[:12]:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = (item.findtext("description") or "").strip()
                key = title.lower()
                if title and key not in seen:
                    seen.add(key)
                    found.append({"title": title, "link": link, "description": desc})
        except Exception as exc:
            logging.warning("RSS unavailable (%s): %s", url, exc)
    keywords = ("major", "ton", "telegram", "crypto", "token", "blockchain")
    relevant = [x for x in found if any(k in x["title"].lower() for k in keywords)]
    return relevant[:3]


def news_impact(title: str) -> str:
    t = title.lower()
    if any(x in t for x in ("listing", "listed", "exchange")):
        return "در صورت تأیید رسمی، می‌تواند دسترسی و نقدشوندگی توکن را افزایش دهد؛ اثر نهایی باید در حجم و قیمت دیده شود."
    if any(x in t for x in ("unlock", "vesting", "supply")):
        return "ممکن است انتظارات عرضه و فشار فروش را تغییر دهد؛ مقدار، زمان‌بندی و دریافت‌کنندگان توکن باید بررسی شوند."
    if any(x in t for x in ("partnership", "integrat", "launch", "upgrade")):
        return "در صورت تأیید و داشتن کاربرد واقعی، می‌تواند به تقاضا و فعالیت اکوسیستم کمک کند؛ اثر قیمتی قطعی نیست."
    if any(x in t for x in ("hack", "exploit", "security", "lawsuit", "ban")):
        return "می‌تواند ریسک اعتماد و نوسان را افزایش دهد؛ جزئیات و تأیید رسمی خبر اهمیت دارد."
    return "اثر مستقیم بر MAJOR از تیتر به‌تنهایی قابل اثبات نیست؛ واکنش قیمت، حجم و اطلاعیه رسمی باید بررسی شود."


def telegram_send(text: str) -> None:
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    response = SESSION.post(url, data={
        "chat_id": CHANNEL_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }, timeout=30)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram API error: {payload}")


def build_report() -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    major_ticker = fetch_binance_ticker("MAJORUSDT")
    btc_ticker = fetch_binance_ticker("BTCUSDT")
    ethbtc_ticker = fetch_binance_ticker("ETHBTC")
    btc_klines = fetch_klines("BTCUSDT", "1d", 60)
    major_klines = fetch_klines("MAJORUSDT", "4h", 120)
    major_ta = technical_analysis(major_klines)
    global_data = fetch_global_data()

    major_price = safe_float(major_ticker.get("lastPrice")) if major_ticker else None
    major_change = safe_float(major_ticker.get("priceChangePercent")) if major_ticker else None
    major_volume = safe_float(major_ticker.get("quoteVolume")) if major_ticker else None
    btc_price = safe_float(btc_ticker.get("lastPrice")) if btc_ticker else None
    btc_change = safe_float(btc_ticker.get("priceChangePercent")) if btc_ticker else None
    ethbtc = safe_float(ethbtc_ticker.get("lastPrice")) if ethbtc_ticker else None

    btc_30d = None
    if btc_klines is not None and len(btc_klines) >= 30:
        btc_30d = (float(btc_klines["close"].iloc[-1]) / float(btc_klines["close"].iloc[-30]) - 1) * 100
    alt_score, alt_count = fetch_altseason_proxy(btc_30d)

    btc_dom = total_cap = btc_cap = eth_cap = total3_proxy = None
    if global_data:
        market_cap = global_data.get("total_market_cap", {})
        btc_dom = safe_float(global_data.get("market_cap_percentage", {}).get("btc"))
        total_cap = safe_float(market_cap.get("usd"))
        btc_cap = safe_float(global_data.get("market_cap_percentage", {}).get("btc"))
        # CoinGecko global endpoint does not expose ETH cap directly in every response;
        # derive BTC cap, then use a dedicated ETH market cap query for a TOTAL3 proxy.
        if total_cap is not None and btc_dom is not None:
            btc_cap_usd = total_cap * btc_dom / 100
            try:
                eth_rows = get_json(f"{COINGECKO}/coins/markets", {"vs_currency": "usd", "ids": "ethereum", "sparkline": "false"})
                eth_cap = safe_float(eth_rows[0].get("market_cap")) if eth_rows else None
            except Exception as exc:
                logging.warning("ETH market cap unavailable: %s", exc)
            if eth_cap is not None:
                total3_proxy = total_cap - btc_cap_usd - eth_cap

    ethbtc_change = safe_float(ethbtc_ticker.get("priceChangePercent")) if ethbtc_ticker else None
    news = fetch_news()

    volume_ratio_text = (f"{major_ta['volume_ratio']:.2f}x"
                         if major_ta["volume_ratio"] is not None else "نامشخص")

    lines = [
        "🚀 <b>گزارش هوشمند روزانه MAJOR</b>",
        "<b>Chartino Market | پایش بازار آلت‌کوین</b>",
        f"🕒 زمان به‌روزرسانی: {now}",
        "",
        "<b>۱) وضعیت خود MAJOR</b>",
        f"💰 قیمت: {fmt_price(major_price)}",
        f"📊 تغییر ۲۴ ساعته: {fmt_pct(major_change)}",
        f"💧 حجم معاملات ۲۴ ساعته: {('$' + format(major_volume, ',.0f')) if major_volume is not None else 'داده در دسترس نیست'}",
        f"📐 روند ۴ ساعته: {major_ta['trend']}",
        f"🟢 حمایت تکنیکال نزدیک: {fmt_price(major_ta['support'])}",
        f"🔴 مقاومت تکنیکال نزدیک: {fmt_price(major_ta['resistance'])}",
        f"📍 وضعیت شکست: {major_ta['breakout']}",
        f"📦 حجم آخرین کندل نسبت به میانگین ۱۹ کندل قبل: {volume_ratio_text}",
        "",
        "<b>۲) وضعیت بیت‌کوین</b>",
        f"₿ قیمت BTC: {fmt_price(btc_price)} | تغییر ۲۴ساعته: {fmt_pct(btc_change)}",
        f"📉 دامیننس BTC: {btc_dom:.2f}%" if btc_dom is not None else "📉 دامیننس BTC: داده در دسترس نیست",
        "",
        "<b>۳) اتریوم و چرخش نقدینگی</b>",
        f"Ξ ETH/BTC: {f'{ethbtc:.6f}' if ethbtc is not None else 'داده در دسترس نیست'} | تغییر ۲۴ساعته: {fmt_pct(ethbtc_change)}",
        "",
        "<b>۴) وضعیت آلت‌کوین‌ها</b>",
        f"🌐 ارزش کل بازار: {('$' + format(total_cap / 1e9, '.1f') + 'B') if total_cap is not None else 'نامشخص'}",
        f"🧮 TOTAL3 تقریبی (کل بازار منهای BTC و ETH): {('$' + format(total3_proxy / 1e9, '.1f') + 'B') if total3_proxy is not None else 'نامشخص'}",
        f"🧭 شاخص قدرت آلت‌ها: {str(alt_score) + '/100' if alt_score is not None else 'نامشخص'}",
        "ℹ️ شاخص قدرت آلت‌ها، برآورد داخلی از عملکرد ۳۰روزه ۴۹ ارز بزرگ نسبت به BTC است؛ شاخص رسمی Altcoin Season نیست.",
        "",
        "<b>۵) اخبار TON و MAJOR</b>",
    ]
    if news:
        for item in news:
            title = html.escape(item["title"][:220])
            link = html.escape(item["link"], quote=True)
            lines.extend([f"📰 <a href=\"{link}\">{title}</a>", f"🔎 اثر احتمالی: {news_impact(item['title'])}"])
    else:
        lines.append("خبر مرتبط و قابل‌استخراج از فیدهای بررسی‌شده پیدا نشد؛ این به معنی نبود خبر نیست.")

    lines.extend([
        "",
        "<b>۶) سناریوهای بازار</b>",
        "🟢 صعودی: BTC باثبات/صعودی + افت دامیننس + رشد ETH/BTC و TOTAL3 + شکست مقاومت MAJOR با افزایش حجم.",
        "🟡 خنثی: بیت‌کوین و دامیننس بدون روند مشخص؛ MAJOR در محدوده حمایت و مقاومت نوسان کند.",
        "🔴 نزولی: افت شدید BTC، افزایش دامیننس یا شکست حمایت MAJOR با حجم فروش بالا.",
        "",
        "<b>۷) جمع‌بندی امروز</b>",
    ])

    positive = sum([
        btc_change is not None and btc_change > 0,
        btc_dom is not None and btc_dom < 55,
        alt_score is not None and alt_score >= 60,
        major_ta["trend"] == "صعودی",
        major_ta["breakout"].startswith("شکست صعودی"),
    ])
    if positive >= 4:
        conclusion = "چند نشانه مثبت هم‌زمان دیده می‌شود؛ بااین‌حال ورود فقط پس از بررسی نمودار، نقدشوندگی و نسبت ریسک به بازده قابل بررسی است."
    elif positive >= 2:
        conclusion = "نشانه‌ها ترکیبی‌اند؛ هنوز برای اعلام شروع حرکت قدرتمند MAJOR تأیید کافی نداریم."
    else:
        conclusion = "شرایط فعلی تأیید کافی برای رشد قدرتمند MAJOR نشان نمی‌دهد؛ صبر برای تغییر ساختار و افزایش حجم منطقی‌تر است."
    lines.extend([
        conclusion,
        "",
        "⚠️ <b>هشدار ریسک:</b> این گزارش تحلیلی و آموزشی است، نه توصیه خرید یا فروش. به‌دلیل احتمال نقدشوندگی پایین MAJOR، از ورود بدون حد ضرر و بررسی عمق بازار خودداری کنید.",
        "🔗 داده‌ها: Binance Public API | CoinGecko Public API | RSS News",
    ])
    message = "\n".join(lines)
    if len(message) > 4000:
        message = message[:3900] + "\n\n… ادامه گزارش به‌دلیل محدودیت طول پیام کوتاه شد."
    return message


def main() -> None:
    report = build_report()
    telegram_send(report)
    logging.info("Daily MAJOR report sent successfully.")


if __name__ == "__main__":
    main()
