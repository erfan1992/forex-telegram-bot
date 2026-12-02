import os
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]

url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

data = {
    "chat_id": CHANNEL_ID,
    "text": "✅ ربات چارتینو با موفقیت به تلگرام وصل شد!\n\nآماده انتشار تحلیل‌های بازار هستیم."
}

response = requests.post(url, json=data, timeout=30)
response.raise_for_status()

print("Message sent successfully!")
