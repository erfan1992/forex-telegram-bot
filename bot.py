
import os
import requests
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

SYMBOLS = {
    1: ("EURUSD=X", "EUR/USD"),
    2: ("GC=F", "GOLD"),
    3: ("BTC-USD", "BTC/USDT"),
    4: ("ETH-USD", "ETH/USDT"),
}

def get_market_data(symbol):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
    params = {"range": "5d", "interval": "1h"}
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(
        url, params=params, headers=headers, timeout=20
    )
    response.raise_for_status()

    result = response.json()["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]

    df = pd.DataFrame({
        "close": quote["close"],
        "high": quote["high"],
        "low": quote["low"],
    }).dropna()

    if len(df) < 30:
        raise ValueError("Not enough market data")

    return df

def create_analysis(symbol, title):
    df = get_market_data(symbol)

    df["ema20"] = df["close"].ewm(span=20).mean()
    df["ema50"] = df["close"].ewm(span=50).mean()

    price = float(df["close"].iloc[-1])
    ema20 = float(df["ema20"].iloc[-1])
    ema50 = float(df["ema50"].iloc[-1])

    support = float(df["low"].tail(24).min())
    resistance = float(df["high"].tail(24).max())

    direction = "BUY" if ema20 > ema50 else "SELL"

    risk = max(
        abs(price - support),
        abs(resistance - price),
        price * 0.002
    )

    if direction == "BUY":
        entry = price
        stop = entry - risk
        targets = [entry + risk, entry + 2*risk, entry + 3*risk]
    else:
        entry = price
        stop = entry + risk
        targets = [entry - risk, entry - 2*risk, entry - 3*risk]

    plt.figure(figsize=(11, 5))
    plt.plot(df.index, df["close"], label="Price")
    plt.plot(df.index, df["ema20"], label="EMA 20")
    plt.plot(df.index, df["ema50"], label="EMA 50")
    plt.axhline(support, linestyle="--", label="Support")
    plt.axhline(resistance, linestyle="--", label="Resistance")
    plt.title(title)
    plt.legend()
    plt.grid(True)
    plt.tight_layout()

    chart_file = "chart.png"
    plt.savefig(chart_file)
    plt.close()

    message = f"""
📊 تحلیل تکنیکال {title}

🕒 تایم‌فریم: H1
💰 قیمت فعلی: {price:.5f}

📈 جهت بر اساس EMA:
{direction}

🟢 حمایت: {support:.5f}
🔴 مقاومت: {resistance:.5f}

🎯 Entry: {entry:.5f}
⛔ Stop Loss: {stop:.5f}

🥇 TP1: {targets[0]:.5f}
🥈 TP2: {targets[1]:.5f}
🥉 TP3: {targets[2]:.5f}

⚠️ این خروجی تحلیل الگوریتمی آزمایشی است؛
سیگنال معاملاتی تأییدشده نیست.
مدیریت ریسک را رعایت کنید.

📡 Chartino Market
"""

    return message, chart_file

def send_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    response = requests.post(
        url,
        json={"chat_id": CHANNEL_ID, "text": message},
        timeout=20
    )
    response.raise_for_status()

def send_photo(message, photo):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
    with open(photo, "rb") as image:
        response = requests.post(
            url,
            data={"chat_id": CHANNEL_ID, "caption": message[:1000]},
            files={"photo": image},
            timeout=30
        )
    response.raise_for_status()

def main():
    slot = int(os.getenv("POST_SLOT", "1"))

    if slot in SYMBOLS:
        symbol, title = SYMBOLS[slot]
        message, chart = create_analysis(symbol, title)
        send_photo(message, chart)
        os.remove(chart)
    else:
        messages = {
            5: "📰 خبر اقتصادی روز\nبرای انتشار خبر معتبر، اتصال منبع خبری لازم است.",
            6: "📰 مرور اخبار بانک مرکزی اروپا\nبرای انتشار خبر معتبر، اتصال منبع خبری لازم است.",
            7: "📰 مرور اخبار اقتصادی آمریکا\nبرای انتشار خبر معتبر، اتصال منبع خبری لازم است.",
            8: "📊 تحلیل اثر اخبار اقتصادی\nپیش از معامله، زمان و اهمیت خبر را بررسی کنید.",
            9: "🎓 آموزش مدیریت ریسک\nدر هر معامله فقط بخشی کوچک از سرمایه را در معرض ریسک قرار دهید.",
            10: "🎓 آموزش معامله‌گری\nحمایت و مقاومت نواحی احتمالی واکنش قیمت هستند، نه تضمین برگشت بازار."
        }
        send_message(messages.get(slot, messages[10]))

    print(f"Post slot {slot} sent successfully.")

if __name__ == "__main__":
    main()
