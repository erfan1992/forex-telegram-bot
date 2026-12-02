
import os
import io
import html
import logging
from datetime import datetime, timezone

import requests
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import feedparser

# ---------------- CONFIG ----------------

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

BINANCE_URLS = [
    "https://data-api.binance.vision/api/v3/klines",
    "https://api.binance.com/api/v3/klines",
]

YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/"

MARKETS = {
    1: {"name": "EUR/USD", "symbol": "EURUSD=X", "source": "yahoo"},
    2: {"name": "GOLD FUTURES (GC=F)", "symbol": "GC=F", "source": "yahoo"},
    3: {"name": "BITCOIN (BTC/USDT)", "symbol": "BTCUSDT", "source": "binance"},
    4: {"name": "ETHEREUM (ETH/USDT)", "symbol": "ETHUSDT", "source": "binance"},
}

TIMEFRAMES = ["5m", "15m", "1h", "4h"]

NEWS_FEEDS = [
    "https://feeds.marketwatch.com/marketwatch/topstories/",
    "https://www.cnbc.com/id/100003114/device/rss/rss.html",
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
]

LESSONS = [
    ("کندل روندی", "کندل روندی بدنه نسبتاً بزرگ و سایه‌های کوچک دارد. این کندل نشان می‌دهد یک طرف بازار در آن بازه کنترل بیشتری داشته است.", "یک کندل روندی صعودی یا نزولی در نمودار پیدا کن. آیا کندل بعدی ادامه حرکت را تأیید کرده است؟"),
    ("کندل سیگنال", "کندل سیگنال، کندلی است که معامله‌گر برای ورود احتمالی به آن توجه می‌کند. کیفیت محل تشکیل کندل به اندازه شکل ظاهری آن اهمیت دارد.", "آخرین کندل سیگنال قابل‌مشاهده را پیدا کن. آیا در نزدیکی حمایت یا مقاومت تشکیل شده است؟"),
    ("پولبک", "پولبک بازگشت موقت قیمت در جریان یک حرکت روندی است. پولبک ضعیف می‌تواند نشانه قدرت روند قبلی باشد.", "یک روند مشخص پیدا کن و اولین پولبک آن را علامت بزن. آیا قیمت دوباره در جهت روند حرکت کرده است؟"),
    ("حمایت و مقاومت", "حمایت ناحیه‌ای است که در آن خریداران ممکن است فعال شوند. مقاومت ناحیه‌ای است که فروشندگان ممکن است وارد شوند. این سطوح بهتر است به شکل ناحیه دیده شوند.", "دو ناحیه حمایت و دو ناحیه مقاومت روی نمودار مشخص کن."),
    ("شکست ناموفق", "شکست ناموفق زمانی رخ می‌دهد که قیمت از یک سطح عبور کند اما نتواند بیرون آن باقی بماند و به محدوده قبلی برگردد.", "یک شکست ناموفق پیدا کن. چه نشانه‌ای نشان داد شکست دوام نداشته است؟"),
    ("بازار رنج", "در بازار رنج، قیمت بین حمایت و مقاومت رفت‌وبرگشت می‌کند و ادامه حرکت در یک جهت مشخص نیست.", "یک محدوده رنج پیدا کن و سقف و کف آن را علامت بزن."),
    ("فشار خرید و فروش", "توالی کندل‌ها، اندازه بدنه‌ها و محل بسته‌شدن آن‌ها می‌تواند نشانه‌ای از فشار خریداران یا فروشندگان باشد.", "در ۱۰ کندل اخیر بررسی کن کدام طرف فشار بیشتری نشان داده است."),
    ("شکست و پولبک", "پس از شکست یک سطح مهم، قیمت گاهی برای آزمایش دوباره همان سطح برمی‌گردد. این بازگشت می‌تواند اطلاعات بیشتری درباره اعتبار شکست بدهد.", "یک شکست همراه با پولبک پیدا کن. آیا سطح شکسته‌شده نقش جدیدی گرفته است؟"),
    ("سایه کندل", "سایه بلند می‌تواند نشان‌دهنده رد قیمت از یک ناحیه باشد؛ اما به‌تنهایی سیگنال قطعی برگشت نیست.", "یک سایه بلند پیدا کن و رفتار کندل‌های بعدی را بررسی کن."),
    ("مدیریت ریسک", "پیش از هر معامله باید نقطه بی‌اعتبارشدن ایده، حد ضرر و اندازه موقعیت مشخص باشد. هیچ الگویی نتیجه قطعی ندارد.", "برای یک سناریوی فرضی، نقطه ورود، حد ضرر و هدف را مشخص کن. نسبت ریسک به بازده چقدر است؟"),
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


# ---------------- DATA ----------------

def fetch_binance(symbol, interval):
    params = {"symbol": symbol, "interval": interval, "limit": 200}
    last_error = None

    for url in BINANCE_URLS:
        try:
            response = requests.get(url, params=params, timeout=20)
            response.raise_for_status()
            rows = response.json()

            if not rows:
                continue

            df = pd.DataFrame(rows, columns=[
                "time", "open", "high", "low", "close", "volume",
                "close_time", "quote_volume", "trades",
                "taker_buy", "taker_buy_quote", "ignore"
            ])

            df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")

            df = df.set_index("time")
            return df[["open", "high", "low", "close", "volume"]].dropna()

        except Exception as exc:
            last_error = exc

    raise RuntimeError(f"Binance data error: {last_error}")


def fetch_yahoo(symbol, interval):
    if interval == "5m":
        yahoo_interval, period = "5m", "5d"
    elif interval == "15m":
        yahoo_interval, period = "15m", "1mo"
    else:
        yahoo_interval, period = "1h", "3mo"

    url = YAHOO_URL + requests.utils.quote(symbol, safe="")
    params = {"range": period, "interval": yahoo_interval}

    response = requests.get(
        url,
        params=params,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=25
    )
    response.raise_for_status()

    result = response.json()["chart"]["result"]
    if not result:
        raise RuntimeError(f"No Yahoo data for {symbol}")

    item = result[0]
    timestamps = item.get("timestamp", [])
    quote = item["indicators"]["quote"][0]

    df = pd.DataFrame({
        "open": quote.get("open", []),
        "high": quote.get("high", []),
        "low": quote.get("low", []),
        "close": quote.get("close", []),
        "volume": quote.get("volume", []),
    }, index=pd.to_datetime(timestamps, unit="s", utc=True))

    df = df.dropna(subset=["open", "high", "low", "close"])

    if interval == "4h":
        df = df.resample("4h").agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }).dropna(subset=["open", "high", "low", "close"])

    return df


def get_data(market, timeframe):
    if market["source"] == "binance":
        return fetch_binance(market["symbol"], timeframe)
    return fetch_yahoo(market["symbol"], timeframe)


# ---------------- CHART ----------------

def draw_candles(ax, df):
    if df.empty:
        raise RuntimeError("Empty chart data")

    dates = mdates.date2num(df.index.to_pydatetime())
    if len(dates) > 1:
        width = max((dates[1] - dates[0]) * 0.65, 0.00001)
    else:
        width = 0.0005

    for x, (_, row) in zip(dates, df.iterrows()):
        rising = row["close"] >= row["open"]
        candle_color = "#32d6a0" if rising else "#ff5c79"

        ax.vlines(
            x, row["low"], row["high"],
            color=candle_color, linewidth=0.8
        )

        bottom = min(row["open"], row["close"])
        height = abs(row["close"] - row["open"])
        if height == 0:
            height = max(abs(row["close"]) * 0.00001, 0.000001)

        ax.add_patch(Rectangle(
            (x - width / 2, bottom),
            width,
            height,
            facecolor=candle_color,
            edgecolor=candle_color,
            linewidth=0.5
        ))


def make_chart(market):
    plt.rcParams.update({"font.size": 7})

    fig, axes = plt.subplots(2, 2, figsize=(15, 9))
    fig.patch.set_facecolor("#0b1220")

    last_price = None

    for ax, timeframe in zip(axes.flatten(), TIMEFRAMES):
        df = get_data(market, timeframe).tail(100).copy()

        if len(df) < 10:
            raise RuntimeError(f"Not enough candles for {timeframe}")

        df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
        df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()

        draw_candles(ax, df)

        dates = mdates.date2num(df.index.to_pydatetime())
        ax.plot(dates, df["ema20"], color="#f5b942", linewidth=1, label="EMA 20")
        ax.plot(dates, df["ema50"], color="#71d7a5", linewidth=1, label="EMA 50")

        support = df["low"].tail(24).min()
        resistance = df["high"].tail(24).max()

        ax.axhline(resistance, color="#ff596e", linestyle="--", linewidth=0.7)
        ax.axhline(support, color="#48d6bd", linestyle="--", linewidth=0.7)

        ax.set_title(timeframe.upper(), color="#f5c75e", loc="left", fontsize=9)
        ax.set_facecolor("#121d2e")
        ax.grid(True, color="#26354a", linewidth=0.4)
        ax.tick_params(colors="#b7c4d5", labelsize=6)
        ax.xaxis_date()
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        for spine in ax.spines.values():
            spine.set_color("#26354a")

        ax.legend(loc="upper left", fontsize=5, facecolor="#121d2e",
                  edgecolor="#26354a", labelcolor="white")

        last_price = float(df["close"].iloc[-1])

    fig.suptitle(
        f"{market['name']}  |  {last_price:.5f}",
        color="#f5c75e", fontsize=15, fontweight="bold"
    )
    fig.text(
        0.5, 0.025,
        "Chartino Market | Candlesticks | EMA20 / EMA50 | Support / Resistance",
        ha="center", color="#c5d0df", fontsize=8
    )

    plt.tight_layout(rect=[0, 0.05, 1, 0.94])

    image = io.BytesIO()
    fig.savefig(image, format="png", dpi=150, facecolor=fig.get_facecolor())
    plt.close(fig)
    image.seek(0)

    return image, last_price


# ---------------- ANALYSIS ----------------

def analyze_market(market):
    df = get_data(market, "1h").tail(100).copy()
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()

    price = float(df["close"].iloc[-1])
    ema20 = float(df["ema20"].iloc[-1])
    ema50 = float(df["ema50"].iloc[-1])

    support = float(df["low"].tail(24).min())
    resistance = float(df["high"].tail(24).max())

    if price > ema20 > ema50:
        trend = "صعودی"
    elif price < ema20 < ema50:
        trend = "نزولی"
    else:
        trend = "خنثی یا نامشخص"

    return (
        f"📊 تحلیل تکنیکال {market['name']}\n\n"
        f"قیمت آخرین کندل دریافت‌شده: {price:.5f}\n"
        f"روند بر اساس EMA20 و EMA50: {trend}\n"
        f"EMA20: {ema20:.5f}\n"
        f"EMA50: {ema50:.5f}\n\n"
        f"حمایت محدوده اخیر: {support:.5f}\n"
        f"مقاومت محدوده اخیر: {resistance:.5f}\n\n"
        "این تحلیل صرفاً یک بررسی الگوریتمی ساده است؛ "
        "سیگنال قطعی خرید یا فروش نیست. قبل از تصمیم معاملاتی، "
        "ساختار قیمت و مدیریت ریسک را بررسی کن."
    )


# ---------------- TELEGRAM ----------------

def send_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    response = requests.post(
        url,
        data={
            "chat_id": CHANNEL_ID,
            "text": message,
            "disable_web_page_preview": True,
        },
        timeout=30
    )
    response.raise_for_status()

    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")


def send_photo(image, caption):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    response = requests.post(
        url,
        data={"chat_id": CHANNEL_ID, "caption": caption[:1000]},
        files={"photo": ("chart.png", image, "image/png")},
        timeout=60
    )
    response.raise_for_status()

    result = response.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")


# ---------------- MARKET POSTS ----------------

def publish_market(slot):
    market = MARKETS[slot]
    image, price = make_chart(market)
    analysis = analyze_market(market)

    send_photo(
        image,
        f"📊 Chartino Market | {market['name']}\n"
        f"آخرین قیمت دریافت‌شده: {price:.5f}\n"
        "نمودار چندتایم‌فریمی"
    )
    send_message(analysis)


# ---------------- NEWS ----------------

def get_news():
    articles = []

    for feed_url in NEWS_FEEDS:
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.entries[:5]:
                title = entry.get("title", "").strip()
                summary = entry.get("summary", "").strip()
                link = entry.get("link", "").strip()

                if title:
                    articles.append({
                        "title": title,
                        "summary": summary[:500],
                        "link": link,
                    })
        except Exception as exc:
            logging.warning("RSS error: %s", exc)

    return articles


def news_impact(title, summary):
    text = (title + " " + summary).lower()

    if any(word in text for word in ["inflation", "cpi", "interest rate", "fed", "federal reserve", "jobs", "payroll"]):
        return (
            "اهمیت بازار: این خبر ممکن است انتظارات نرخ بهره و ارزش دلار را تغییر دهد. "
            "در صورت تقویت انتظارات افزایش نرخ بهره، دلار ممکن است حمایت شود؛ "
            "اما واکنش واقعی به جزئیات خبر و انتظارات قبلی بستگی دارد."
        )

    if any(word in text for word in ["gold", "bullion", "treasury yield"]):
        return (
            "اهمیت بازار: طلا می‌تواند به تغییرات دلار، بازده اوراق و انتظارات نرخ بهره واکنش نشان دهد. "
            "جهت اثر قطعی نیست و باید رفتار قیمت تأیید کند."
        )

    if any(word in text for word in ["bitcoin", "crypto", "ethereum", "sec", "etf"]):
        return (
            "اهمیت بازار: این خبر ممکن است بر احساسات بازار رمزارزها و نوسان BTC و ETH اثر بگذارد. "
            "شدت اثر به جزئیات خبر و واکنش معامله‌گران بستگی دارد."
        )

    return (
        "اهمیت بازار: اثر این خبر هنوز مشخص نیست. "
        "برای ارزیابی، واکنش دلار، طلا، یورو و رمزارزها پس از انتشار خبر را بررسی کنید."
    )


def publish_news():
    articles = get_news()

    if not articles:
        send_message(
            "📰 خبر تازه‌ای از فیدهای خبری دریافت نشد.\n"
            "این موضوع به معنی نبود خبر مهم در بازار نیست."
        )
        return

    article = articles[0]
    impact = news_impact(article["title"], article["summary"])

    message = (
        f"📰 خبر بازار | Chartino Market\n\n"
        f"🔹 {article['title']}\n\n"
        f"خلاصه: {article['summary'] or 'خلاصه‌ای در منبع موجود نبود.'}\n\n"
        f"📈 تحلیل احتمالی اثر بازار:\n{impact}\n\n"
        f"⚠️ تحلیل اثر خبر، تفسیر احتمالی است و تضمین جهت قیمت نیست.\n"
        f"منبع: {article['link']}"
    )

    send_message(message)


def publish_news_category(category):
    articles = get_news()

    if category == "crypto":
        keywords = ["bitcoin", "crypto", "ethereum", "blockchain", "digital asset"]
    elif category == "europe":
        keywords = ["europe", "euro", "ecb", "eurozone", "germany", "france"]
    else:
        keywords = ["usa", "united states", "fed", "federal reserve", "dollar", "treasury"]

    filtered = [
        a for a in articles
        if any(k in (a["title"] + " " + a["summary"]).lower() for k in keywords)
    ]

    if not filtered:
        send_message(
            f"📰 خبر مرتبط با دسته {category} در فیدهای بررسی‌شده پیدا نشد."
        )
        return

    article = filtered[0]
    impact = news_impact(article["title"], article["summary"])

    send_message(
        f"📰 خبر بازار | {category.upper()}\n\n"
        f"{article['title']}\n\n"
        f"{article['summary']}\n\n"
        f"📊 تحلیل اثر احتمالی:\n{impact}\n\n"
        f"⚠️ این تحلیل قطعی نیست.\n"
        f"منبع: {article['link']}"
    )


# ---------------- EDUCATION ----------------

def lesson_for_today():
    day = datetime.now(timezone.utc).timetuple().tm_yday
    return LESSONS[(day - 1) % len(LESSONS)]


def publish_lesson():
    title, explanation, exercise = lesson_for_today()

    try:
        image, _ = make_chart(MARKETS[1])
        send_photo(
            image,
            f"🎓 آموزش روزانه Chartino Market\nموضوع: {title}"
        )
    except Exception as exc:
        logging.warning("Lesson chart failed: %s", exc)

    send_message(
        f"🎓 آموزش پرایس اکشن\n"
        f"موضوع: {title}\n\n"
        f"{explanation}\n\n"
        f"📌 تمرین امروز:\n{exercise}\n\n"
        "این آموزش با الهام از مفاهیم پرایس اکشن ال بروکس "
        "و با بیان مستقل تهیه شده است."
    )


def publish_exercise():
    title, explanation, exercise = lesson_for_today()

    send_message(
        f"✍️ تمرین روزانه Chartino Market\n"
        f"موضوع: {title}\n\n"
        f"تمرین:\n{exercise}\n\n"
        "پاسخ را با مشاهده نمودار و توضیح دلیل خودت یادداشت کن.\n"
        "فقط گفتن صعودی یا نزولی کافی نیست؛ شواهد قیمت را بنویس."
    )


# ---------------- MAIN ----------------

def main():
    slot = int(os.getenv("SLOT", "1"))

    logging.info("Starting Chartino Market. Slot=%s", slot)

    if slot in MARKETS:
        publish_market(slot)
    elif slot == 5:
        publish_news()
    elif slot == 6:
        publish_news_category("europe")
    elif slot == 7:
        publish_news_category("usa")
    elif slot == 8:
        publish_news_category("crypto")
    elif slot == 9:
        publish_lesson()
    elif slot == 10:
        publish_exercise()
    else:
        raise ValueError("SLOT must be between 1 and 10")

    logging.info("Chartino Market finished successfully.")


if __name__ == "__main__":
    main()
