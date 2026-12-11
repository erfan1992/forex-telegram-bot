import os
import io
import logging
import time
from datetime import datetime, timezone

import requests
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle, FancyBboxPatch
import feedparser

# ==================================================
# CHARTINO MARKET
# ==================================================

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

PRICE_API_URL = "https://backend.gheymat.online/api/prices"
NOBITEX_BASE_URL = "https://apiv2.nobitex.ir"
NOBITEX_STATS_URL = f"{NOBITEX_BASE_URL}/market/stats"
NOBITEX_OHLC_URL = f"{NOBITEX_BASE_URL}/market/udf/history"
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/"

MARKETS = {
    1: {"name": "EUR/USD", "symbol": "EURUSD=X", "source": "yahoo"},
    2: {"name": "GOLD FUTURES (GC=F)", "symbol": "GC=F", "source": "yahoo"},
    3: {"name": "BITCOIN (BTC/USDT)", "symbol": "BTCUSDT", "source": "nobitex"},
    4: {"name": "ETHEREUM (ETH/USDT)", "symbol": "ETHUSDT", "source": "nobitex"},
}
TIMEFRAMES = ["5m", "15m", "1h", "4h"]
NEWS_FEEDS = [
    "https://feeds.marketwatch.com/marketwatch/topstories/",
    "https://www.cnbc.com/id/100003114/device/rss/rss.html",
    "https://www.coindesk.com/arc/outboundfeeds/rss/",
]

LESSONS = [
    ("کندل روندی", "کندل روندی بدنه نسبتاً بزرگ و سایه‌های کوچک دارد. این کندل نشان می‌دهد یک طرف بازار در آن بازه کنترل بیشتری داشته است.", "یک کندل روندی پیدا کن. آیا کندل بعدی حرکت را تأیید کرده است؟"),
    ("کندل سیگنال", "کندل سیگنال می‌تواند موقعیت احتمالی ورود را نشان دهد؛ اما محل تشکیل آن به اندازه شکل ظاهری اهمیت دارد.", "یک کندل سیگنال پیدا کن و محل تشکیل آن را بررسی کن."),
    ("پولبک", "پولبک بازگشت موقت قیمت در جریان یک حرکت روندی است.", "یک روند مشخص پیدا کن و اولین پولبک آن را علامت بزن."),
    ("حمایت و مقاومت", "حمایت ناحیه‌ای است که خریداران ممکن است فعال شوند. مقاومت ناحیه‌ای است که فروشندگان ممکن است وارد شوند.", "دو ناحیه حمایت و دو ناحیه مقاومت مشخص کن."),
    ("شکست ناموفق", "شکست ناموفق زمانی رخ می‌دهد که قیمت از یک سطح عبور کند اما نتواند بیرون آن باقی بماند.", "یک شکست ناموفق پیدا کن و رفتار کندل بعدی را بررسی کن."),
    ("بازار رنج", "در بازار رنج، قیمت بین حمایت و مقاومت رفت‌وبرگشت می‌کند.", "یک محدوده رنج پیدا کن و سقف و کف آن را مشخص کن."),
    ("فشار خرید و فروش", "توالی کندل‌ها، اندازه بدنه‌ها و محل بسته‌شدن آن‌ها می‌تواند نشانه فشار خریداران یا فروشندگان باشد.", "در ۱۰ کندل اخیر فشار خریداران و فروشندگان را بررسی کن."),
    ("شکست و پولبک", "پس از شکست یک سطح مهم، قیمت گاهی برای آزمایش دوباره همان سطح برمی‌گردد.", "یک شکست همراه با پولبک پیدا کن."),
    ("سایه کندل", "سایه بلند می‌تواند نشانه رد قیمت از یک ناحیه باشد؛ اما به‌تنهایی سیگنال قطعی برگشت نیست.", "یک سایه بلند پیدا کن و کندل‌های بعدی را بررسی کن."),
    ("مدیریت ریسک", "پیش از هر معامله باید نقطه بی‌اعتبارشدن ایده، حد ضرر و اندازه موقعیت مشخص باشد.", "برای یک سناریوی فرضی، ورود، حد ضرر و هدف را مشخص کن."),
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

# ==================================================
# PRICE API (Gheymat.online)
# ==================================================

def get_market_prices():
    try:
        response = requests.get(PRICE_API_URL, headers={"Accept": "application/json"}, timeout=20)
        response.raise_for_status()
        result = response.json()
        return result.get("data", [])
    except requests.RequestException as exc:
        logging.error("Price API Error: %s", exc)
        return []


def format_market_prices():
    items = get_market_prices()
    if not items:
        return "⚠️ دریافت قیمت‌های بازار از سایت ناموفق بود."
    lines = ["📊 گزارش قیمت بازار | Chartino Market", "━━━━━━━━━━━━━━━━━━"]
    for item in items:
        name_data = item.get("name") or {}
        name = name_data.get("fa") or item.get("symbol", "نامشخص")
        price = item.get("sell_price")
        change = item.get("change")
        if price is None:
            continue
        line = f"💰 {name}: {price}"
        if change is not None:
            line += f" | تغییر: {change}"
        lines.append(line)
    lines += ["━━━━━━━━━━━━━━━━━━", "📡 منبع: Gheymat.online"]
    return "\n".join(lines)

# ==================================================
# DATA / CANDLE FETCHING
# ==================================================

CANDLE_CACHE = {}
LAST_NOBITEX_REQUEST = 0.0
NOBITEX_RESOLUTIONS = {"5m": "5", "15m": "15", "1h": "60", "4h": "240"}
NOBITEX_SECONDS = {"5m": 300, "15m": 900, "1h": 3600, "4h": 14400}


def fetch_nobitex(symbol, interval):
    global LAST_NOBITEX_REQUEST
    cache_key = (symbol, interval)
    if cache_key in CANDLE_CACHE:
        return CANDLE_CACHE[cache_key].copy()
    elapsed = time.monotonic() - LAST_NOBITEX_REQUEST
    if LAST_NOBITEX_REQUEST and elapsed < 1.05:
        time.sleep(1.05 - elapsed)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    response = requests.get(
        NOBITEX_OHLC_URL,
        params={"symbol": symbol, "resolution": NOBITEX_RESOLUTIONS[interval], "to": now_ts, "countback": 180},
        headers={"Accept": "application/json", "User-Agent": "ChartinoMarket/1.0"}, timeout=30,
    )
    LAST_NOBITEX_REQUEST = time.monotonic()
    response.raise_for_status()
    payload = response.json()
    if payload.get("s") != "ok":
        raise RuntimeError(f"Nobitex OHLC unavailable for {symbol} {interval}: {payload.get('errmsg') or payload.get('s')}")
    columns = {key: payload.get(key, []) for key in ("t", "o", "h", "l", "c", "v")}
    count = min((len(value) for value in columns.values()), default=0)
    if count == 0:
        raise RuntimeError(f"No Nobitex candles for {symbol} {interval}")
    df = pd.DataFrame({
        "time": columns["t"][:count], "open": columns["o"][:count],
        "high": columns["h"][:count], "low": columns["l"][:count],
        "close": columns["c"][:count], "volume": columns["v"][:count],
    })
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    seconds = NOBITEX_SECONDS[interval]
    df = df[df["time"].astype("int64") // 10**9 + seconds <= now_ts]
    df = df.dropna(subset=["open", "high", "low", "close"]).set_index("time").sort_index()
    df = df[["open", "high", "low", "close", "volume"]]
    if df.empty:
        raise RuntimeError(f"No closed Nobitex candles for {symbol} {interval}")
    CANDLE_CACHE[cache_key] = df.copy()
    return df


def fetch_yahoo(symbol, interval):
    if interval == "5m":
        yahoo_interval, period = "5m", "5d"
    elif interval == "15m":
        yahoo_interval, period = "15m", "1mo"
    else:
        yahoo_interval, period = "1h", "3mo"
    response = requests.get(
        YAHOO_URL + requests.utils.quote(symbol, safe=""),
        params={"range": period, "interval": yahoo_interval},
        headers={"User-Agent": "Mozilla/5.0"}, timeout=25,
    )
    response.raise_for_status()
    result = response.json().get("chart", {}).get("result")
    if not result:
        error = response.json().get("chart", {}).get("error")
        raise RuntimeError(f"No Yahoo data for {symbol}: {error}")
    item = result[0]
    quote = item["indicators"]["quote"][0]
    timestamps = item.get("timestamp", [])
    df = pd.DataFrame({
        "open": quote.get("open", []), "high": quote.get("high", []),
        "low": quote.get("low", []), "close": quote.get("close", []),
        "volume": quote.get("volume", []),
    }, index=pd.to_datetime(timestamps, unit="s", utc=True))
    df = df.dropna(subset=["open", "high", "low", "close"])
    if len(df) > 1:
        df = df.iloc[:-1].copy()
    if interval == "4h":
        df = df.resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna(subset=["open", "high", "low", "close"])
    return df


def get_data(market, timeframe):
    return fetch_nobitex(market["symbol"], timeframe) if market["source"] == "nobitex" else fetch_yahoo(market["symbol"], timeframe)

# ==================================================
# FRACTALS ARE USED INTERNALLY ONLY TO ANCHOR TRENDLINES
# No fractal markers are drawn on charts.
# ==================================================

def find_fractals(df):
    highs, lows = [], []
    for i in range(2, len(df) - 2):
        high, low = df["high"].iloc[i], df["low"].iloc[i]
        if high > df["high"].iloc[i-2:i].max() and high > df["high"].iloc[i+1:i+3].max():
            highs.append((i, float(high)))
        if low < df["low"].iloc[i-2:i].min() and low < df["low"].iloc[i+1:i+3].min():
            lows.append((i, float(low)))
    return highs, lows


def line_value(p1, p2, x):
    x1, y1 = p1
    x2, y2 = p2
    return y2 if x2 == x1 else y1 + ((y2 - y1) / (x2 - x1)) * (x - x1)


def get_trendlines(highs, lows):
    down_line = up_line = None
    if len(highs) >= 2:
        p1, p2 = highs[-2], highs[-1]
        if p2[0] > p1[0] and p2[1] < p1[1]:
            down_line = (p1, p2)
    if len(lows) >= 2:
        p1, p2 = lows[-2], lows[-1]
        if p2[0] > p1[0] and p2[1] > p1[1]:
            up_line = (p1, p2)
    return down_line, up_line


def detect_breakouts(df, down_line, up_line):
    result = {"confirmed": None, "wick": None, "false": None, "retest": None}
    if len(df) < 3:
        return result
    i, previous_i = len(df) - 1, len(df) - 2
    current, previous = df.iloc[-1], df.iloc[-2]
    if down_line:
        now_line, prev_line = line_value(*down_line, i), line_value(*down_line, previous_i)
        if current["close"] > now_line and previous["close"] <= prev_line:
            result["confirmed"] = "bullish"
        elif current["high"] > now_line and current["close"] <= now_line:
            result["wick"] = "bullish"
        if previous["high"] > prev_line and previous["close"] <= prev_line and current["close"] <= now_line:
            result["false"] = "bullish"
        if previous["close"] > prev_line and current["low"] <= now_line and current["close"] > now_line:
            result["retest"] = "bullish"
    if up_line:
        now_line, prev_line = line_value(*up_line, i), line_value(*up_line, previous_i)
        if current["close"] < now_line and previous["close"] >= prev_line:
            result["confirmed"] = "bearish"
        elif current["low"] < now_line and current["close"] >= now_line:
            result["wick"] = "bearish"
        if previous["low"] < prev_line and previous["close"] >= prev_line and current["close"] >= now_line:
            result["false"] = "bearish"
        if previous["close"] < prev_line and current["high"] >= now_line and current["close"] < now_line:
            result["retest"] = "bearish"
    return result

# ==================================================
# CHART DRAWING
# ==================================================

BG = "#0b1220"
PANEL = "#172638"
AX_BG = "#121d2e"
GRID = "#26354a"
TEXT = "#d6e0ec"
GREEN = "#32d6a0"
RED = "#ff5c79"
CYAN = "#42c7d5"


def draw_candles(ax, df):
    dates = mdates.date2num(df.index.to_pydatetime())
    width = (dates[1] - dates[0]) * 0.65 if len(dates) > 1 else 0.0005
    for x, (_, row) in zip(dates, df.iterrows()):
        color = GREEN if row["close"] >= row["open"] else RED
        ax.vlines(x, row["low"], row["high"], color=color, linewidth=0.85)
        bottom = min(row["open"], row["close"])
        height = max(abs(row["close"] - row["open"]), max(abs(row["close"]) * 0.00001, 0.000001))
        ax.add_patch(Rectangle((x - width / 2, bottom), width, height, facecolor=color, edgecolor=color, linewidth=0.4))


def draw_trendline(ax, df, dates, trendline, color):
    if not trendline:
        return
    p1, p2 = trendline
    x1, x2 = p1[0], len(df) - 1
    ax.plot([dates[x1], dates[x2]], [line_value(p1, p2, x1), line_value(p1, p2, x2)], color=color, linewidth=1.6, alpha=0.95)


def trend_state(df):
    if len(df) < 55:
        return "NEUTRAL"
    close = df["close"].astype(float)
    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    price = float(close.iloc[-1])
    if price > ema20.iloc[-1] > ema50.iloc[-1] and ema20.iloc[-1] >= ema20.iloc[-4]:
        return "BULLISH"
    if price < ema20.iloc[-1] < ema50.iloc[-1] and ema20.iloc[-1] <= ema20.iloc[-4]:
        return "BEARISH"
    return "NEUTRAL"


def calculate_directional_estimate(market, timeframe_dfs):
    """Heuristic directional estimate for the visual panel; separate from scanner scoring."""
    m5 = timeframe_dfs.get("5m")
    m15 = timeframe_dfs.get("15m")
    h1 = timeframe_dfs.get("1h")
    h4 = timeframe_dfs.get("4h")
    if h1 is None or len(h1) < 30:
        return {"up": 50, "down": 50, "bias": "NEUTRAL", "momentum": "NEUTRAL", "swing": "NEUTRAL", "internal": "NEUTRAL", "alignment": "Mixed alignment"}

    # Momentum: direction and relative strength of recent H1 price movement.
    h1_close = h1["close"].astype(float)
    lookback = min(6, len(h1_close) - 1)
    momentum_pct = (float(h1_close.iloc[-1]) / float(h1_close.iloc[-1-lookback]) - 1) * 100 if lookback else 0
    if momentum_pct > 0.12:
        momentum = "UP"
    elif momentum_pct < -0.12:
        momentum = "DOWN"
    else:
        momentum = "NEUTRAL"

    # Swing trend uses H4 with H1 as fallback; internal trend uses M15 and M5.
    swing = trend_state(h4) if h4 is not None and len(h4) >= 55 else trend_state(h1)
    internal_states = [trend_state(x) for x in (m5, m15) if x is not None and len(x) >= 55]
    if internal_states.count("BULLISH") > internal_states.count("BEARISH"):
        internal = "BULLISH"
    elif internal_states.count("BEARISH") > internal_states.count("BULLISH"):
        internal = "BEARISH"
    else:
        internal = "NEUTRAL"

    # Weighted heuristic score. These are directional scores, not calibrated probabilities.
    up_score = down_score = 0.0
    if momentum == "UP": up_score += 1.5
    elif momentum == "DOWN": down_score += 1.5
    if swing == "BULLISH": up_score += 3.0
    elif swing == "BEARISH": down_score += 3.0
    if internal == "BULLISH": up_score += 2.0
    elif internal == "BEARISH": down_score += 2.0
    h1_state = trend_state(h1)
    if h1_state == "BULLISH": up_score += 2.0
    elif h1_state == "BEARISH": down_score += 2.0

    total = up_score + down_score
    if total == 0:
        up_pct = down_pct = 50
    else:
        # Keep a neutral baseline so the display does not imply certainty.
        up_pct = int(round(50 + 40 * (up_score - down_score) / (up_score + down_score + 2.0)))
        up_pct = max(10, min(90, up_pct))
        down_pct = 100 - up_pct
    bias = "BULLISH" if up_pct >= 56 else "BEARISH" if up_pct <= 44 else "NEUTRAL"
    aligned_states = [s for s in (swing, internal, h1_state) if s != "NEUTRAL"]
    if len(aligned_states) >= 2 and len(set(aligned_states)) == 1:
        alignment = "Strong alignment"
    elif len(aligned_states) >= 2:
        alignment = "Mixed alignment"
    else:
        alignment = "Weak alignment"
    return {"up": up_pct, "down": down_pct, "bias": bias, "momentum": momentum, "swing": swing, "internal": internal, "alignment": alignment}


def draw_probability_panel(ax, estimate):
    ax.set_facecolor(PANEL)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    # Rounded panel border
    border = FancyBboxPatch((0.5, 2), 99, 96, boxstyle="round,pad=0.45,rounding_size=2.5", linewidth=1.0, edgecolor="#34475b", facecolor=PANEL, transform=ax.transData)
    ax.add_patch(border)
    bias = estimate["bias"]
    bias_color = GREEN if bias == "BULLISH" else RED if bias == "BEARISH" else "#f5c75e"
    ax.text(3, 88, "PROBABILITY | HEURISTIC DIRECTIONAL ESTIMATE", color=CYAN, fontsize=9, fontweight="bold", va="center")
    ax.text(96, 88, f"{bias}  {'↑' if bias == 'BULLISH' else '↓' if bias == 'BEARISH' else '↔'}", color=bias_color, fontsize=9, fontweight="bold", ha="right", va="center")
    # UP/DOWN horizontal bar
    x0, y0, width, height = 3, 73, 94, 7
    ax.add_patch(FancyBboxPatch((x0, y0), width, height, boxstyle="round,pad=0.2,rounding_size=2", facecolor=RED, edgecolor="none"))
    green_width = width * estimate["up"] / 100
    ax.add_patch(FancyBboxPatch((x0, y0), max(green_width, 0.5), height, boxstyle="round,pad=0.2,rounding_size=2", facecolor=GREEN, edgecolor="none"))
    ax.text(4, 62, f"↑  UP", color=TEXT, fontsize=8, va="center")
    ax.text(96, 62, f"{estimate['up']}%", color=GREEN, fontsize=8, fontweight="bold", ha="right", va="center")
    ax.text(4, 50, f"↓  DOWN", color=TEXT, fontsize=8, va="center")
    ax.text(96, 50, f"{estimate['down']}%", color=RED, fontsize=8, fontweight="bold", ha="right", va="center")
    ax.plot([3, 97], [43, 43], color="#34475b", linewidth=0.6)
    rows = [
        ("Momentum", estimate["momentum"], GREEN if estimate["momentum"] == "UP" else RED if estimate["momentum"] == "DOWN" else "#f5c75e"),
        ("Swing Trend", estimate["swing"], GREEN if estimate["swing"] == "BULLISH" else RED if estimate["swing"] == "BEARISH" else "#f5c75e"),
        ("Internal Trend", estimate["internal"], GREEN if estimate["internal"] == "BULLISH" else RED if estimate["internal"] == "BEARISH" else "#f5c75e"),
        ("Alignment", estimate["alignment"], GREEN if estimate["alignment"] == "Strong alignment" else "#f5c75e"),
    ]
    y = 37
    for label, value, color in rows:
        ax.text(3, y, label, color=TEXT, fontsize=8, va="center")
        ax.text(96, y, value, color=color, fontsize=8, fontweight="bold", ha="right", va="center")
        y -= 9
        if y > 5:
            ax.plot([3, 97], [y + 5, y + 5], color="#2b3d51", linewidth=0.45)
    ax.text(50, 4, "Percentages are heuristic scores, not calibrated probabilities. Closed candles only.", color="#9aafc2", fontsize=5.5, ha="center", va="center")


def make_chart(market):
    fig = plt.figure(figsize=(15, 11), facecolor=BG)
    gs = fig.add_gridspec(3, 2, height_ratios=[1, 1, 0.82], hspace=0.22, wspace=0.12)
    axes = [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])]
    panel_ax = fig.add_subplot(gs[2, :])
    last_price = None
    timeframe_signals = {}
    timeframe_dfs = {}

    for ax, timeframe in zip(axes, TIMEFRAMES):
        df = get_data(market, timeframe).tail(150).copy()
        if len(df) < 55:
            raise RuntimeError(f"Not enough data for {timeframe}: {len(df)} candles")
        timeframe_dfs[timeframe] = df.copy()
        df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
        df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
        highs, lows = find_fractals(df)
        down_line, up_line = get_trendlines(highs, lows)
        timeframe_signals[timeframe] = detect_breakouts(df, down_line, up_line)

        draw_candles(ax, df)
        dates = mdates.date2num(df.index.to_pydatetime())
        ax.plot(dates, df["ema20"], color="#f5b942", linewidth=0.9)
        ax.plot(dates, df["ema50"], color="#71d7a5", linewidth=0.9)
        support = float(df["low"].tail(24).min())
        resistance = float(df["high"].tail(24).max())
        ax.axhline(resistance, color=RED, linestyle="--", linewidth=0.65, alpha=0.8)
        ax.axhline(support, color="#48d6bd", linestyle="--", linewidth=0.65, alpha=0.8)
        # Trendlines remain active in calculations and visible on the chart.
        draw_trendline(ax, df, dates, down_line, RED)
        draw_trendline(ax, df, dates, up_line, GREEN)

        ax.set_title(timeframe.upper(), color="#f5c75e", loc="left", fontsize=9, fontweight="bold")
        ax.set_facecolor(AX_BG)
        ax.grid(True, color=GRID, linewidth=0.35, alpha=0.8)
        ax.tick_params(colors="#b7c4d5", labelsize=6)
        ax.xaxis_date()
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d %H:%M"))
        for spine in ax.spines.values():
            spine.set_color(GRID)
        # Deliberately no fractal markers, breakout symbols or legend.
        last_price = float(df["close"].iloc[-1])

    estimate = calculate_directional_estimate(market, timeframe_dfs)
    draw_probability_panel(panel_ax, estimate)
    fig.suptitle(f"{market['name']}  |  {last_price:.8g}", color="#f5c75e", fontsize=15, fontweight="bold", y=0.985)
    fig.subplots_adjust(top=0.94, bottom=0.035, left=0.045, right=0.985)
    image = io.BytesIO()
    fig.savefig(image, format="png", dpi=150, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    image.seek(0)
    return image, last_price, timeframe_signals, estimate

# ==================================================
# MARKET ANALYSIS
# ==================================================

def analyze_market(market, timeframe_signals, estimate=None):
    df = get_data(market, "1h").tail(100).copy()
    if len(df) < 50:
        raise RuntimeError("Not enough 1h data for analysis")
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    price = float(df["close"].iloc[-1])
    ema20, ema50 = float(df["ema20"].iloc[-1]), float(df["ema50"].iloc[-1])
    support, resistance = float(df["low"].tail(24).min()), float(df["high"].tail(24).max())
    trend = "🟢 صعودی" if price > ema20 > ema50 else "🔴 نزولی" if price < ema20 < ema50 else "🟡 خنثی یا نامشخص"
    message = (
        f"📊 تحلیل تکنیکال | {market['name']}\n━━━━━━━━━━━━━━\n\n"
        f"💰 قیمت آخرین کندل: {price:.8g}\n\n📈 وضعیت روند: {trend}\n"
        f"🟠 EMA20: {ema20:.8g}\n🔵 EMA50: {ema50:.8g}\n\n"
        f"🟢 حمایت مهم: {support:.8g}\n🔴 مقاومت مهم: {resistance:.8g}\n\n"
        "━━━━━━━━━━━━━━\n📐 وضعیت خطوط روند و رویدادهای اخیر:\n"
    )
    for timeframe in TIMEFRAMES:
        signals = timeframe_signals.get(timeframe, {})
        message += f"\n⏱ تایم‌فریم {timeframe.upper()}:\n"
        if signals.get("confirmed") == "bullish":
            message += "🟢 شکست صعودی خط روند تأیید شد.\n"
        elif signals.get("confirmed") == "bearish":
            message += "🔴 شکست نزولی خط روند تأیید شد.\n"
        elif signals.get("wick") == "bullish":
            message += "🟡 سایه کندل از خط روند نزولی عبور کرده؛ شکست تأیید نشده.\n"
        elif signals.get("wick") == "bearish":
            message += "🟡 سایه کندل از خط روند صعودی عبور کرده؛ شکست تأیید نشده.\n"
        elif signals.get("false") == "bullish":
            message += "⚠️ نشانه شکست صعودی ناموفق مشاهده شد.\n"
        elif signals.get("false") == "bearish":
            message += "⚠️ نشانه شکست نزولی ناموفق مشاهده شد.\n"
        elif signals.get("retest") == "bullish":
            message += "🔵 پولبک به خط روند شکسته‌شده از بالا مشاهده شد.\n"
        elif signals.get("retest") == "bearish":
            message += "🔵 پولبک به خط روند شکسته‌شده از پایین مشاهده شد.\n"
        else:
            message += "⚪ شکست یا پولبک تازه‌ای شناسایی نشد.\n"
    if estimate:
        message += (
            "\n━━━━━━━━━━━━━━\n"
            "📊 برآورد جهت احتمالی بازار (امتیاز الگوریتمی):\n"
            f"🟢 UP: {estimate['up']}%  |  🔴 DOWN: {estimate['down']}%\n"
            f"🧭 جهت غالب: {estimate['bias']}\n"
            f"⚡ Momentum: {estimate['momentum']}\n"
            f"📈 Swing Trend: {estimate['swing']}\n"
            f"📉 Internal Trend: {estimate['internal']}\n"
            f"🔗 Alignment: {estimate['alignment']}\n"
            "⚠️ درصدها برآورد ابتکاری الگوریتم هستند و احتمال آماری کالیبره‌شده نیستند.\n"
        )
    message += "\n⚠️ این تحلیل الگوریتمی است و سیگنال قطعی خرید یا فروش نیست.\n🛡 مدیریت ریسک را فراموش نکن.\n\n© Chartino Market"
    return message

# ==================================================
# TELEGRAM
# ==================================================

def telegram_post(method, *, data=None, files=None, timeout=60):
    response = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/{method}", data=data, files=files, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram API error: {payload}")
    return payload


def send_message(message):
    telegram_post("sendMessage", data={"chat_id": CHANNEL_ID, "text": message, "disable_web_page_preview": True}, timeout=30)


def send_photo(image, caption):
    telegram_post("sendPhoto", data={"chat_id": CHANNEL_ID, "caption": caption[:1000]}, files={"photo": ("chart.png", image.getvalue(), "image/png")}, timeout=60)

# ==================================================
# MARKET POSTS
# ==================================================

def publish_market(slot):
    market = MARKETS[slot]
    image, price, signals, estimate = make_chart(market)
    caption = (
        f"📊 Chartino Market | {market['name']}\n"
        f"💰 آخرین قیمت کندل بسته‌شده: {price:.8g}\n"
        "📈 کندل‌ها | EMA20 / EMA50 | حمایت و مقاومت\n"
        "📐 خطوط روند صعودی و نزولی\n"
        "📊 برآورد جهت بازار در پایین نمودار\n"
        "⏱ M5 | M15 | H1 | H4"
    )
    send_photo(image, caption)
    send_message(analyze_market(market, signals, estimate))


def publish_prices():
    send_message(format_market_prices())

# ==================================================
# NEWS
# ==================================================

def get_news():
    articles = []
    for url in NEWS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:5]:
                title = entry.get("title", "").strip()
                summary = entry.get("summary", "").strip()
                link = entry.get("link", "").strip()
                if title:
                    articles.append({"title": title, "summary": summary[:500], "link": link})
        except Exception as exc:
            logging.warning("RSS error: %s", exc)
    return articles


def news_impact(title, summary):
    text = (title + " " + summary).lower()
    if any(w in text for w in ["inflation", "cpi", "interest rate", "fed", "federal reserve", "jobs", "payroll"]):
        return "📊 این خبر ممکن است انتظارات نرخ بهره و ارزش دلار را تغییر دهد. تقویت انتظارات افزایش نرخ بهره می‌تواند از دلار حمایت کند؛ اما واکنش واقعی به جزئیات خبر و انتظارات قبلی بستگی دارد."
    if any(w in text for w in ["gold", "bullion", "treasury yield"]):
        return "🥇 طلا ممکن است به تغییرات دلار، بازده اوراق و انتظارات نرخ بهره واکنش نشان دهد. جهت اثر قطعی نیست و باید رفتار قیمت بررسی شود."
    if any(w in text for w in ["bitcoin", "crypto", "ethereum", "sec", "etf"]):
        return "₿ این خبر ممکن است بر احساسات بازار رمزارزها و نوسان BTC و ETH اثر بگذارد. شدت اثر به جزئیات خبر و واکنش معامله‌گران بستگی دارد."
    return "🌍 اثر این خبر هنوز مشخص نیست. واکنش دلار، طلا، یورو و رمزارزها باید بررسی شود."


def publish_news():
    articles = get_news()
    if not articles:
        send_message("📰 خبر تازه‌ای از فیدهای بررسی‌شده دریافت نشد.")
        return
    article = articles[0]
    send_message(
        f"📰 خبر بازار | Chartino Market\n\n🔹 {article['title']}\n\n"
        f"📝 خلاصه: {article['summary'] or 'خلاصه در منبع موجود نبود.'}\n\n"
        f"📈 تحلیل اثر احتمالی:\n{news_impact(article['title'], article['summary'])}\n\n"
        f"⚠️ این تفسیر احتمالی است، نه پیش‌بینی قطعی.\n🔗 منبع: {article['link']}"
    )


def publish_news_category(category):
    articles = get_news()
    keywords = {
        "crypto": ["bitcoin", "crypto", "ethereum", "blockchain", "digital asset"],
        "europe": ["europe", "euro", "ecb", "eurozone", "germany", "france"],
        "usa": ["usa", "united states", "fed", "federal reserve", "dollar", "treasury"],
    }
    if category not in keywords:
        raise ValueError(f"Unknown news category: {category}")
    filtered = [a for a in articles if any(w in (a["title"] + " " + a["summary"]).lower() for w in keywords[category])]
    if not filtered:
        send_message(f"📰 خبر مرتبط با {category.upper()} در فیدهای بررسی‌شده پیدا نشد.")
        return
    article = filtered[0]
    send_message(
        f"📰 خبر بازار | {category.upper()}\n\n🔹 {article['title']}\n\n"
        f"📝 {article['summary'] or 'خلاصه در منبع موجود نبود.'}\n\n"
        f"📊 تحلیل اثر احتمالی:\n{news_impact(article['title'], article['summary'])}\n\n"
        f"⚠️ این تفسیر قطعی نیست.\n🔗 منبع: {article['link']}"
    )

# ==================================================
# EDUCATION
# ==================================================

def lesson_for_today():
    day = datetime.now(timezone.utc).timetuple().tm_yday
    return LESSONS[(day - 1) % len(LESSONS)]


def publish_lesson():
    title, explanation, exercise = lesson_for_today()
    try:
        image, _, _, _ = make_chart(MARKETS[1])
        send_photo(image, f"🎓 آموزش روزانه Chartino Market\n📚 موضوع: {title}")
    except Exception as exc:
        logging.warning("Lesson chart failed: %s", exc)
    send_message(
        f"🎓 آموزش پرایس اکشن\n📚 موضوع: {title}\n\n📝 {explanation}\n\n"
        f"✍️ تمرین امروز:\n{exercise}\n\n"
        "این آموزش با الهام از مفاهیم پرایس اکشن ال بروکس و با بیان مستقل تهیه شده است."
    )


def publish_exercise():
    title, _, exercise = lesson_for_today()
    send_message(f"✍️ تمرین روزانه Chartino Market\n📚 موضوع: {title}\n\n🧠 تمرین:\n{exercise}\n\nپاسخ را با مشاهده نمودار و توضیح دلیل خودت یادداشت کن.")

# ==================================================
# DYNAMIC NOBITEX SCANNER | ALL ACTIVE SPOT ASSETS
# ==================================================

def get_all_nobitex_spot_markets():
    response = requests.get(NOBITEX_STATS_URL, headers={"Accept": "application/json", "User-Agent": "ChartinoMarket/1.0"}, timeout=30)
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != "ok":
        raise RuntimeError(f"Nobitex market stats error: {payload}")
    stats = payload.get("stats") or {}
    by_asset = {}
    for market_key, info in stats.items():
        if not isinstance(info, dict) or "-" not in market_key:
            continue
        base, quote = market_key.lower().split("-", 1)
        if quote not in ("usdt", "rls") or base in ("", "rls") or info.get("isClosed") is True:
            continue
        try:
            latest = float(info.get("latest") or 0)
            volume = float(info.get("volumeSrc") or 0)
        except (TypeError, ValueError):
            continue
        if latest <= 0:
            continue
        priority = 0 if quote == "usdt" else 1
        candidate = {
            "name": f"{base.upper()}/{quote.upper()}", "symbol": f"{base.upper()}{quote.upper()}",
            "source": "nobitex", "base": base.upper(), "quote": quote.upper(),
            "day_change": float(info.get("dayChange") or 0), "volume": volume,
            "latest": latest, "is_closed": False, "_priority": priority,
        }
        previous = by_asset.get(base)
        if previous is None or priority < previous["_priority"]:
            by_asset[base] = candidate
    markets = list(by_asset.values())
    for market in markets:
        market.pop("_priority", None)
    markets.sort(key=lambda item: item["base"])
    return markets


def evaluate_scan_candidate(market):
    """اسکن H1؛ امتیازدهی موجود حفظ شده است."""
    df = get_data(market, "1h").tail(100).copy()
    if len(df) < 55:
        return None
    df["ema20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["ema50"] = df["close"].ewm(span=50, adjust=False).mean()
    last, prev = df.iloc[-1], df.iloc[-2]
    price, prev_price = float(last["close"]), float(prev["close"])
    if price <= 0 or prev_price <= 0:
        return None
    highs, lows = find_fractals(df)
    down_line, up_line = get_trendlines(highs, lows)
    signals = detect_breakouts(df, down_line, up_line)
    ema_bull_cross = float(prev["ema20"]) <= float(prev["ema50"]) and float(last["ema20"]) > float(last["ema50"])
    ema_bear_cross = float(prev["ema20"]) >= float(prev["ema50"]) and float(last["ema20"]) < float(last["ema50"])
    previous_high = float(df["high"].iloc[-21:-1].max())
    previous_low = float(df["low"].iloc[-21:-1].min())
    range_break_bull, range_break_bear = price > previous_high, price < previous_low
    avg_volume = float(df["volume"].iloc[-21:-1].mean()) if "volume" in df else 0.0
    current_volume = float(last.get("volume", 0) or 0)
    volume_surge = avg_volume > 0 and current_volume >= avg_volume * 1.8
    candle_move_pct = abs((price / prev_price - 1) * 100)
    momentum_event = volume_surge and candle_move_pct >= 1.5
    reasons, score = [], 0
    if signals.get("confirmed"):
        reasons.append("شکست خط روند تأییدشده"); score += 5
    if signals.get("false"):
        reasons.append("شکست ناموفق احتمالی"); score += 3
    if signals.get("retest"):
        reasons.append("پولبک به خط روند"); score += 3
    if ema_bull_cross or ema_bear_cross:
        reasons.append("تقاطع تازه EMA20 و EMA50"); score += 4
    if range_break_bull or range_break_bear:
        reasons.append("شکست سقف/کف ۲۰ کندل اخیر"); score += 4
    if momentum_event:
        reasons.append("حرکت پرقدرت همراه با افزایش حجم"); score += 3
    if score < 4:
        return None
    direction = "صعودی" if (signals.get("confirmed") == "bullish" or ema_bull_cross or range_break_bull) else "نزولی" if (signals.get("confirmed") == "bearish" or ema_bear_cross or range_break_bear) else "نیازمند بررسی بیشتر"
    market["scan_direction"], market["scan_reasons"], market["scan_score"], market["scan_change"] = direction, reasons, score, candle_move_pct
    return market


def publish_all_crypto_scan(max_posts=5):
    markets = get_all_nobitex_spot_markets()
    logging.info("Nobitex scanner found %s active unique assets", len(markets))
    if not markets:
        send_message("⚠️ اسکن رمزارزها انجام نشد؛ فهرست بازارهای فعال نوبیتکس خالی بود.")
        return
    candidates, failed = [], 0
    for index, market in enumerate(markets, start=1):
        try:
            candidate = evaluate_scan_candidate(market)
            if candidate:
                candidates.append(candidate)
        except Exception as exc:
            failed += 1
            logging.warning("Scan failed for %s: %s", market.get("symbol"), exc)
        if index % 25 == 0:
            logging.info("Scanned %s/%s Nobitex assets", index, len(markets))
    candidates.sort(key=lambda item: (item["scan_score"], item["volume"]), reverse=True)
    selected = candidates[:max_posts]
    logging.info("Nobitex scan completed: assets=%s candidates=%s failed=%s selected=%s", len(markets), len(candidates), failed, len(selected))
    if not selected:
        logging.info("No significant technical event found; no channel post sent.")
        return
    send_message(
        "🔎 اسکن خودکار بازار نوبیتکس | Chartino Market\n"
        f"📊 دارایی‌های بررسی‌شده: {len(markets)}\n"
        f"🚨 رویدادهای تکنیکال شناسایی‌شده: {len(candidates)}\n"
        f"📌 تعداد گزارش‌های منتخب برای انتشار: {len(selected)}\n"
        "━━━━━━━━━━━━━━\nفقط رویدادهای برجسته منتشر می‌شوند؛ این گزارش‌ها سیگنال قطعی معامله نیستند."
    )
    for market in selected:
        try:
            image, price, signals, estimate = make_chart(market)
            caption = (
                f"📊 Chartino Market | {market['name']}\n"
                f"💰 آخرین قیمت کندل بسته‌شده: {price:.8g}\n"
                f"🧭 جهت اولیه: {market['scan_direction']}\n"
                f"🚨 رویداد: {'، '.join(market['scan_reasons'])}\n"
                "📈 EMA20 / EMA50 | خطوط روند\n"
                "📊 برآورد جهت بازار در پایین نمودار\n"
                "⏱ M5 | M15 | H1 | H4"
            )
            send_photo(image, caption)
            send_message(analyze_market(market, signals, estimate))
            time.sleep(1)
        except Exception as exc:
            logging.exception("Publishing failed for %s: %s", market.get("symbol"), exc)

# ==================================================
# MAIN
# ==================================================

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
    elif slot == 11:
        publish_prices()
    elif slot == 12:
        publish_all_crypto_scan()
    else:
        raise ValueError("SLOT must be between 1 and 12")
    logging.info("Chartino Market finished successfully.")


if __name__ == "__main__":
    main()