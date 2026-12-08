import os
import requests

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("CHAT_ID")
SYMBOL = "BTCUSDT"

def send(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    try:
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=10)
    except Exception as e:
        print(f"Telegram Error: {e}")

def main():
    try:
        url = "https://data-api.binance.vision/api/v3/klines"
        r = requests.get(url, params={"symbol": SYMBOL, "interval": "5m", "limit": 20}, timeout=15)
        klines = r.json()
        closed = klines[-2]
        o = float(closed[1]); h = float(closed[2]); l = float(closed[3]); c = float(closed[4])
        closes = [float(k[4]) for k in klines[:-1]]
        k = 2 / (5 + 1)
        ema = closes[0]
        for price in closes[1:]:
            ema = price * k + ema * (1 - k)
        bullish = c > o
        bearish = c < o
        if o < ema and c < ema and bullish:
            entry = h
            sl = l
            target = entry + (entry - sl)
            send(f"🟢 BTC LONG Entry Bani\nCandle: O {o} H {h} L {l} C {c}\n5 EMA: {round(ema,2)}\nEntry: {entry}\nSL: {sl}\nTarget 1R: {target}")
            return
        if o > ema and c > ema and bearish:
            entry = l
            sl = h
            target = entry - (sl - entry)
            send(f"🔴 BTC SHORT Entry Bani\nCandle: O {o} H {h} L {l} C {c}\n5 EMA: {round(ema,2)}\nEntry: {entry}\nSL: {sl}\nTarget 1R: {target}")
            return
        print(f"No Entry - Close {c} EMA {round(ema,2)}")
    except Exception as e:
        print(f"Bot Error: {e}")
        send(f"Bot Error: {e}")

if __name__ == "__main__":
    main()
