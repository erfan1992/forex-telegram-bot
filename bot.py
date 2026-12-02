
import os
import requests
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import feedparser

from datetime import datetime, timezone
from matplotlib.patches import Rectangle

# =========================
# TELEGRAM SETTINGS
# =========================

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

HEADERS = {"User-Agent": "ChartinoMarket/1.0"}

# =========================
# MARKET SYMBOLS
# =========================

MARKETS = {
    1: ("EURUSD=X", "EUR/USD", "forex"),
    2: ("GC=F", "GOLD", "forex"),
    3: ("BTCUSDT", "BTC/USDT", "crypto"),
    4: ("ETHUSDT", "ETH/USDT", "crypto"),
}

# =========================
# DAILY EDUCATION
# Original explanations of Al Brooks
# price-action concepts
# =========================

LESSONS = [
    {
        "title": "کندل سیگنال",
        "lesson": "کندل سیگنال، کندلی است که معامله‌گر پس از مشاهده آن احتمال ورود به معامله را بررسی می‌کند. محل بسته‌شدن، اندازه بدنه و جایگاه کندل در ساختار بازار اهمیت دارند.",
        "exercise": "در نمودار EUR/USD سه کندل سیگنال پیدا کن. کدام‌یک بسته‌شدن قوی‌تری دارد؟ دلیل خود را توضیح بده."
    },
    {
        "title": "کندل روند",
        "lesson": "کندل روند معمولاً بدنه نسبتاً بزرگی دارد و نزدیک سقف یا کف خود بسته می‌شود. این ویژگی می‌تواند نشانه قدرت نسبی خریداران یا فروشندگان باشد.",
        "exercise": "یک کندل صعودی و یک کندل نزولی قوی پیدا کن. محل بسته‌شدن آن‌ها را با هم مقایسه کن."
    },
    {
        "title": "پولبک",
        "lesson": "پولبک حرکت موقت قیمت در خلاف جهت روند است. معامله‌گر بررسی می‌کند آیا حرکت اصلاحی ضعیف‌تر از حرکت اصلی است یا نشانه تغییر روند دیده می‌شود.",
        "exercise": "یک روند صعودی پیدا کن و اولین پولبک آن را مشخص کن. چه نشانه‌ای از بازگشت خریداران می‌بینی؟"
    },
    {
        "title": "شکست حمایت و مقاومت",
        "lesson": "شکست زمانی رخ می‌دهد که قیمت از یک سطح یا محدوده مهم عبور کند. هر شکست موفق نیست و باید احتمال شکست ناموفق را هم بررسی کرد.",
        "exercise": "یک شکست مقاومت پیدا کن. آیا قیمت بالای مقاومت باقی مانده یا دوباره به محدوده برگشته است؟"
    },
    {
        "title": "شکست ناموفق",
        "lesson": "وقتی قیمت از سطحی عبور می‌کند اما نمی‌تواند در آن سوی سطح باقی بماند، احتمال شکست ناموفق مطرح می‌شود. واکنش بعد از شکست اهمیت زیادی دارد.",
        "exercise": "یک شکست ناموفق در نمودار پیدا کن و نقطه‌ای را مشخص کن که شکست اعتبار خود را از دست داده است."
    },
    {
        "title": "سقف و کف دوقلو",
        "lesson": "در سقف یا کف دوقلو، قیمت دو بار به ناحیه‌ای نزدیک واکنش نشان می‌دهد. این الگو می‌تواند نشانه ضعف حرکت قبلی باشد، اما به‌تنهایی تأیید برگشت نیست.",
        "exercise": "یک سقف دوقلو یا کف دوقلو پیدا کن. آیا شکست خط میانی یا تأیید دیگری مشاهده می‌کنی؟"
    },
    {
        "title": "محدوده معاملاتی",
        "lesson": "در محدوده معاملاتی، قیمت بین حمایت و مقاومت حرکت می‌کند و روند مشخصی ندارد. معامله در میانه محدوده معمولاً موقعیت جذابی ایجاد نمی‌کند.",
        "exercise": "یک محدوده معاملاتی رسم کن و سقف، کف و میانه آن را مشخص کن."
    },
    {
        "title": "خط روند",
        "lesson": "خط روند برای نمایش جهت حرکت بازار به کار می‌رود. شکست خط روند به‌تنهایی به معنی تغییر قطعی روند نیست و باید ساختار قیمت نیز بررسی شود.",
        "exercise": "روی نمودار سه کف بالاتر در یک روند صعودی مشخص کن و خط روند را رسم کن."
    },
    {
        "title": "گپ قیمتی",
        "lesson": "گپ یا فاصله قیمتی می‌تواند در اثر تغییر سریع انتظارات بازار یا بازگشایی بازار ایجاد شود. رفتار قیمت پس از گپ برای تحلیل اهمیت دارد.",
        "exercise": "یک گپ قیمتی پیدا کن و بررسی کن قیمت آن را پر کرده یا در جهت گپ ادامه داده است."
    },
    {
        "title": "نسبت ریسک به بازده",
        "lesson": "پیش از ورود باید فاصله حد ضرر و هدف سود مشخص شود. حتی تحلیل درست نیز بدون مدیریت ریسک می‌تواند به زیان منجر شود.",
        "exercise": "برای یک معامله فرضی، Entry و Stop Loss و Target تعیین کن و نسبت ریسک به بازده را محاسبه کن."
    },
]

def current_lesson():
    day = datetime.now(timezone.utc).date().toordinal()
    return LESSONS[day % len(LESSONS)]

# =========================
# MARKET DATA
# =========================

def get_binance_data(symbol, interval):
    url = "https://data-api.binance.vision/api/v3/klines"
    response = requests.get(
        url,
        params={
            "symbol": symbol,
            "interval": interval,
            "limit": 100
        },
        headers=HEADERS,
        timeout=25
    )
    response.raise_for_status()

    rows = response.json()
    df = pd.DataFrame(rows, columns=[
        "time", "open", "high", "low", "close",
        "volume", "close_time", "quote_volume",
        "trades", "buy_volume", "buy_quote_volume", "ignore"
    ])

    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    df["time"] = df["time"].dt.tz_localize(None)

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col])

    return df.set_index("time")

def get_yahoo_data(symbol, interval):
    ranges = {
        "5m": "5d",
        "15m": "5d",
        "1h": "1mo"
    }

    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

    response = requests.get(
        url,
        params={
            "range": ranges[interval],
            "interval": interval
        },
        headers=HEADERS,
        timeout=25
    )
    response.raise_for_status()

    result = response.json()["chart"]["result"]
    if not result:
        raise ValueError("No Yahoo market data")

    result = result[0]
    quote = result["indicators"]["quote"][0]

    df = pd.DataFrame({
        "open": quote["open"],
        "high": quote["high"],
        "low": quote["low"],
        "close": quote["close"],
        "volume": quote.get("volume")
    })

    df.index = pd.to_datetime(
        result["timestamp"], unit="s", utc=True
    ).tz_localize(None)

    return df.dropna(subset=["open", "high", "low", "close"])

def get_market_data(symbol, market_type, timeframe):
    if market_type == "crypto":
        return get_binance_data(symbol, timeframe)

    if timeframe == "4h":
        hourly = get_yahoo_data(symbol, "1h")
        return hourly.resample("4h").agg({
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum"
        }).dropna()

    return get_yahoo_data(symbol, timeframe)

# =========================
# CANDLESTICK CHART
# =========================

def draw_candles(ax, df):
    if len(df) < 2:
        return

    dates = mdates.date2num(df.index.to_pydatetime())
    width = (dates[1] - dates[0]) * 0.65

    for x, (_, row) in zip(dates, df.iterrows()):
        color = "#20c997" if row["close"] >= row["open"] else "#ff5573"

        ax.vlines(
            x, row["low"], row["high"],
            color=color, linewidth=1
        )

        bottom = min(row["open"], row["close"])
        height = abs(row["close"] - row["open"])

        if height == 0:
            height = max(abs(row["close"]) * 0.00001, 0.000001)

        ax.add_patch(Rectangle(
            (x - width / 2, bottom),
            width,
            height,
            facecolor=color,
            edgecolor=color,
            linewidth=0.6
        ))

    ax.xaxis_date()
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

def style_axis(ax, title):
    ax.set_facecolor("#111e30")
    ax.set_title(title, color="#f4c76b", loc="left", fontsize=10)
    ax.tick_params(colors="#cbd5e1", labelsize=7)
    ax.grid(color="#34445b", alpha=0.5, linewidth=0.5)

    for spine in ax.spines.values():
        spine.set_color("#34445b")

def add_ema(df):
    df = df.copy()
    df["ema20"] = df["close"].ewm(span=20).mean()
    df["ema50"] = df["close"].ewm(span=50).mean()
    return df

def make_market_chart(symbol, title, market_type):
    frames = ["5m", "15m", "1h", "4h"]
    data = {}

    for frame in frames:
        data[frame] = add_ema(
            get_market_data(symbol, market_type, frame)
        )

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    fig.patch.set_facecolor("#0b1422")

    for ax, frame in zip(axes.flat, frames):
        df = data[frame].tail(65)
        draw_candles(ax, df)

        ax.plot(
            df.index, df["ema20"],
            color="#f5a742", linewidth=1, label="EMA 20"
        )
        ax.plot(
            df.index, df["ema50"],
            color="#55b978", linewidth=1, label="EMA 50"
        )

        support = df["low"].tail(24).min()
        resistance = df["high"].tail(24).max()

        ax.axhline(support, color="#20c997", linestyle="--", linewidth=0.8)
        ax.axhline(resistance, color="#ff5573", linestyle="--", linewidth=0.8)

        style_axis(ax, frame.upper())
        ax.legend(
            loc="upper left",
            fontsize=6,
            facecolor="#172438",
            labelcolor="white"
        )

    price = float(data["1h"]["close"].iloc[-1])
    change = (
        price / float(data["1h"]["close"].iloc[-2]) - 1
    ) * 100

    fig.suptitle(
        f"{title}  |  {price:.5f}  |  {change:+.2f}% ",
        color="#f4c76b",
        fontsize=15,
        fontweight="bold"
    )

    fig.text(
        0.5, 0.015,
        "Chartino Market  |  Candlesticks  |  EMA20 / EMA50  |  Support / Resistance",
        color="#aab7c8",
        ha="center",
        fontsize=8
    )

    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    filename = "market_chart.png"
    plt.savefig(filename, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)

    return filename, data, price, change

# =========================
# MARKET ANALYSIS
# =========================

def analyze_market(title, data, price):
    df = data["1h"]

    ema20 = float(df["ema20"].iloc[-1])
    ema50 = float(df["ema50"].iloc[-1])

    support = float(df["low"].tail(24).min())
    resistance = float(df["high"].tail(24).max())

    direction = "صعودی" if ema20 > ema50 else "نزولی"

    risk = max(
        abs(price - support),
        abs(resistance - price),
        abs(price * 0.002)
    )

    if ema20 > ema50:
        entry = price
        stop = entry - risk
        targets = [entry + risk, entry + 2*risk, entry + 3*risk]
        bias = "سناریوی صعودی تا زمانی معتبر است که ساختار حمایتی حفظ شود."
    else:
        entry = price
        stop = entry + risk
        targets = [entry - risk, entry - 2*risk, entry - 3*risk]
        bias = "سناریوی نزولی تا زمانی معتبر است که قیمت زیر مقاومت باقی بماند."

    return f"""📊 تحلیل تکنیکال {title}

💰 آخرین قیمت: {price:.5f}
🕒 تایم‌فریم: M5 / M15 / H1 / H4

📈 جهت EMA20/EMA50: {direction}

🟢 حمایت: {support:.5f}
🔴 مقاومت: {resistance:.5f}

🎯 Entry: {entry:.5f}
⛔ Stop Loss: {stop:.5f}

🥇 TP1: {targets[0]:.5f}
🥈 TP2: {targets[1]:.5f}
🥉 TP3: {targets[2]:.5f}

🔍 سناریو:
{bias}

⚠️ خروجی الگوریتمی و آزمایشی است؛
پیش از معامله شکست یا برگشت قیمت را تأیید کنید.
📡 Chartino Market
"""

# =========================
# ECONOMIC NEWS RSS
# =========================

NEWS_FEEDS = [
    "https://feeds.marketwatch.com/marketwatch/topstories/",
    "https://www.cnbc.com/id/100003114/device/rss/rss.html",
    "https://www.coindesk.com/arc/outboundfeeds/rss/"
]

def get_news():
    articles = []

    for url in NEWS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for item in feed.entries[:8]:
                title = item.get("title", "").strip()
                summary = item.get("summary", "").strip()
                link = item.get("link", "")

                if title:
                    articles.append({
                        "title": title,
                        "summary": summary[:700],
                        "link": link
                    })
        except Exception as error:
            print("News feed error:", error)

    return articles

def analyze_news(article):
    text = (article["title"] + " " + article["summary"]).lower()

    if any(word in text for word in ["inflation", "cpi", "fed", "interest rate", "federal reserve"]):
        impact = (
            "این خبر می‌تواند انتظارات نرخ بهره آمریکا و بازده اوراق را تغییر دهد. "
            "دلار و طلا ممکن است به داده و لحن سیاست‌گذار واکنش نشان دهند."
        )
    elif any(word in text for word in ["ecb", "europe", "euro", "eurozone"]):
        impact = (
            "این خبر ممکن است انتظارات نرخ بهره اروپا و ارزش یورو را تغییر دهد. "
            "واکنش EUR/USD به تفاوت چشم‌انداز اروپا و آمریکا بستگی دارد."
        )
    elif any(word in text for word in ["bitcoin", "crypto", "ethereum", "digital asset"]):
        impact = (
            "این خبر می‌تواند بر احساس ریسک و جریان سرمایه در بازار رمزارزها اثر بگذارد. "
            "واکنش قیمت و حجم معاملات باید بررسی شود."
        )
    else:
        impact = (
            "اثر بازار به جزئیات خبر و واکنش معامله‌گران بستگی دارد. "
            "برای نتیجه‌گیری باید قیمت، حجم و سطوح تکنیکال بررسی شوند."
        )

    return impact

def publish_news(slot):
    articles = get_news()

    if slot == 6:
        articles = [
            a for a in articles
            if any(w in (a["title"] + a["summary"]).lower()
                   for w in ["euro", "ecb", "europe", "eurozone"])
        ]
    elif slot == 7:
        articles = [
            a for a in articles
            if any(w in (a["title"] + a["summary"]).lower()
                   for w in ["fed", "federal reserve", "us ", "dollar", "inflation"])
        ]
    elif slot == 8:
        articles = [
            a for a in articles
            if any(w in (a["title"] + a["summary"]).lower()
                   for w in ["bitcoin", "crypto", "ethereum"])
        ]

    if not articles:
        send_message(
            "📰 مرور اخبار Chartino Market\n\n"
            "در منابع خبری متصل، خبر مرتبط و قابل تأییدی پیدا نشد. "
            "از انتشار خبر ساختگی خودداری شد."
        )
        return

    article = articles[0]
    impact = analyze_news(article)

    message = f"""📰 خبر و تحلیل بازار | Chartino Market

{article['title']}

🔎 خلاصه خبر:
{article['summary'] or 'خلاصه تکمیلی در منبع خبر موجود است.'}

📊 تحلیل اثر احتمالی:
{impact}

📈 سناریوی صعودی:
در صورت تأیید واکنش مثبت قیمت و عبور از مقاومت مهم، احتمال ادامه حرکت صعودی بررسی می‌شود.

📉 سناریوی نزولی:
در صورت ضعف قیمت و شکست حمایت، احتمال فشار فروش بیشتر بررسی می‌شود.

⚠️ این تحلیل سناریویی است، نه پیش‌بینی قطعی.
منبع: {article['link']}
"""

    send_message(message[:4000])

# =========================
# EDUCATION POSTS
# =========================

def publish_lesson():
    lesson = current_lesson()

    filename, data, price, change = make_market_chart(
        "EURUSD=X", "EUR/USD - Lesson Chart", "forex"
    )

    caption = (
        "🎓 درس روز Chartino Market\n"
        + lesson["title"]
        + "\n\n"
        + lesson["lesson"]
    )

    send_photo(caption, filename)
    os.remove(filename)

    send_message(
        "🎓 درس روز | پرایس اکشن\n\n"
        + lesson["title"]
        + "\n\n"
        + lesson["lesson"]
        + "\n\n"
        + "آموزش با بیان اختصاصی بر اساس مفاهیم پرایس اکشن ال بروکس."
    )

def publish_exercise():
    lesson = current_lesson()

    send_message(
        "✍️ تمرین روز Chartino Market\n\n"
        + "📚 موضوع: " + lesson["title"]
        + "\n\n📝 تمرین:\n"
        + lesson["exercise"]
        + "\n\n💬 پاسخ خود را برای بررسی آماده کنید."
    )

# =========================
# TELEGRAM
# =========================

def send_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHANNEL_ID,
            "text": message,
            "disable_web_page_preview": True
        },
        timeout=25
    )
    response.raise_for_status()

def send_photo(caption, filename):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"

    with open(filename, "rb") as photo:
        response = requests.post(
            url,
            data={
                "chat_id": CHANNEL_ID,
                "caption": caption[:1000]
            },
            files={"photo": photo},
            timeout=40
        )

    response.raise_for_status()

# =========================
# MAIN SCHEDULE
# =========================

def main():
    slot = int(os.getenv("POST_SLOT", "1"))

    if slot in MARKETS:
        symbol, title, market_type = MARKETS[slot]

        filename, data, price, change = make_market_chart(
            symbol, title, market_type
        )

        message = analyze_market(title, data, price)
        send_photo("📊 Chartino Market | " + title, filename)
        send_message(message)
        os.remove(filename)

    elif slot in (5, 6, 7, 8):
        publish_news(slot)

    elif slot == 9:
        publish_lesson()

    elif slot == 10:
        publish_exercise()

    else:
        raise ValueError("Invalid POST_SLOT")

    print(f"Chartino Market slot {slot} published.")

if __name__ == "__main__":
    main()
