import requests, os, datetime
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT=os.environ.get("TELEGRAM_CHAT_ID")
def sd(m):
    u="https://api.telegram.org/bot"+TOKEN+"/sendMessage"
    requests.post(u,data={"chat_id":CHAT,"text":m},timeout=15)
def gj(p):
    r=requests.get("https://data-api.binance.vision"+p,timeout=15)
    return r.json()
try:
    r=gj("/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=5")
    price=float(r[-1][4])
    msg="TEST OK - BTC Price: "+str(int(price))
    print(msg)
    sd(msg)
except Exception as e:
    print("Error:",e)
    sd("Bot Error: "+str(e))
