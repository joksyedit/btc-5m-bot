import requests, os, datetime
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
TOTAL_FUND = 7000.0
BASE_LEVERAGE = 10
TRADE_COINS = [("BTCUSDT","BTC"),("ETHUSDT","ETH"),("PAXGUSDT","GOLD")]
def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
    except Exception as e:
        print("Telegram Error:", e)
def get_json(path):
    bases = ["https://data-api.binance.vision","https://api.binance.us","https://api.binance.com"]
    headers = {"User-Agent":"Mozilla/5.0","Accept":"application/json"}
    for base in bases:
        try:
            resp = requests.get(base+path, headers=headers, timeout=15)
            data = resp.json()
            if isinstance(data, dict) and "code" in data:
                continue
            return data
        except Exception:
            continue
    return None
def get_ema(closes, period=5):
    out=[]
    ema=closes[0]
    k=2/(period+1)
    for c in closes:
        ema=c*k+ema*(1-k)
        out.append(ema)
    return out
def candle_detail(r):
    if len(r) < 5:
        return ("Normal", 0, "Normal Candle")
    o2=float(r[-3][1]); c2=float(r[-3][4])
    o1=float(r[-2][1]); c1=float(r[-2][4]); h1=float(r[-2][2]); l1=float(r[-2][3])
    o=float(r[-1][1]); c=float(r[-1][4])
    def body(oo,cc):
        return abs(cc-oo)
    def upper(hh,oo,cc):
        return hh-max(oo,cc)
    def lower(ll,oo,cc):
        return min(oo,cc)-ll
    b1=body(o1,c1); u1=upper(h1,o1,c1); lw1=lower(l1,o1,c1); tot1=h1-l1
    if c2<o2 and c>o and c>(o2+c2)/2:
        return ("MORNING_STAR", 95, "MORNING STAR - 3 Candle ka sabse strong LONG Pattern")
    if c2>o2 and c<o and c<(o2+c2)/2:
        return ("EVENING_STAR", 95, "EVENING STAR - 3 Candle ka sabse strong SHORT Pattern")
    if c2>o2 and c1>o1 and c>o and c1>c2 and c>c1:
        return ("THREE_WHITE", 90, "3 WHITE SOLDIERS - Lagatar 3 Bullish Candle, upar jayega")
    if c2<o2 and c1<o1 and c<o and c1<c2 and c<c1:
        return ("THREE_BLACK", 90, "3 BLACK CROWS - Lagatar 3 Bearish Candle, neeche jayega")
    if c1>o1 and c2<o2 and c1>o2 and o1<c2:
        return ("BULLISH_ENGULFING", 90, "BULLISH ENGULFING - Buyer ne pura control le liya, Strong LONG")
    if c1<o1 and c2>o2 and c1<o2 and o1>c2:
        return ("BEARISH_ENGULFING", 90, "BEARISH ENG
