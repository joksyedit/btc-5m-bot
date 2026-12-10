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

# ===== SARE CANDLESTICK PATTERN =====
def candle_detail(r):
    # r = klines list, last 3 band hui candle se check karega
    if len(r) < 5:
        return ("Normal", 0, "Normal Candle")
    o2=float(r[-3][1]); c2=float(r[-3][4]); h2=float(r[-3][2]); l2=float(r[-3][3])
    o1=float(r[-2][1]); c1=float(r[-2][4]); h1=float(r[-2][2]); l1=float(r[-2][3])
    o=float(r[-1][1]); c=float(r[-1][4]); h=float(r[-1][2]); l=float(r[-1][3])
    # Helper
    def body(oo,cc):
        return abs(cc-oo)
    def upper(hh,oo,cc):
        return hh-max(oo,cc)
    def lower(ll,oo,cc):
        return min(oo,cc)-ll
    b1=body(o1,c1); u1=upper(h1,o1,c1); lw1=lower(l1,o1,c1); tot1=h1-l1
    # 3 Candle Pattern - Sabse pehle
    # Morning Star - Pehli bearish badi, dusri chhoti Doji, teesri bullish badi
    if c2<o2 and body(o2,c2)>tot1*0.3 and body(o,c)<body(o1,c1)*1.5 and c>o and c> (o2+c2)/2:
        return ("MORNING_STAR", 95, "MORNING STAR - 3 Candle ka sabse strong LONG Pattern, neeche se bada reversal aayega")
    if c2>o2 and body(o2,c2)>tot1*0.3 and c<o and c< (o2+c2)/2:
        return ("EVENING_STAR", 95, "EVENING STAR - 3 Candle ka sabse strong SHORT Pattern, upar se bada reversal aayega")
    # 3 White Soldiers
    if c2>o2 and c1>o1 and c>o and c1>c2 and c>c1:
        return ("THREE_WHITE", 90, "3 WHITE SOLDIERS - Lagatar 3 Bullish Candle, Buyer bahut strong hain, upar jayega")
    if c2<o2 and c1<o1 and c<o and c1<c2 and c<c1:
        return ("THREE_BLACK", 90, "3 BLACK CROWS - Lagatar 3 Bearish Candle, Seller bahut strong hain, neeche jayega")
    # Engulfing - 2 Candle
    if c1>o1 and c2<o2 and c1>o2 and o1<c2:
        return ("BULLISH_ENGULFING", 90, "BULLISH ENGULFING - Buyer ne pura control le liya, Strong LONG")
    if c1<o1 and c2>o2 and c1<o2 and o1>c2:
        return ("BEARISH_ENGULFING", 90, "BEARISH ENGULFING - Seller ne pura control le liya, Strong SHORT")
    # Piercing / Dark Cloud
    if c2<o2 and c1>o1 and o1<c2 and c1>(o2+c2)/2:
        return ("PIERCING", 80, "PIERCING LINE - Support pe Buyer wapas aa gaye, LONG ka signal")
    if c2>o2 and c1<o1 and o1>c2 and c1<(o2+c2)/2:
        return ("DARK_CLOUD", 80, "DARK CLOUD COVER - Resistance pe Seller wapas aa gaye, SHORT ka signal")
    # Harami
    if body(o2,c2)>body(o1,c1)*1.5 and c1>o1 and c2<o2:
        return ("BULLISH_HARAMI", 75, "BULLISH HARAMI - Neeche se reversal ki taiyari, LONG ka halka signal")
    if body(o2,c2)>body(o1,c1)*1.5 and c1<o1 and c2>o2:
        return ("BEARISH_HARAMI", 75, "BEARISH HARAMI - Upar se reversal ki taiyari, SHORT ka halka signal")
    # Single Candle - Hammer / Shooting Star / Doji / Marubozu
    if tot1==0:
        return ("Normal", 0, "Normal Candle")
    if lw1> b1*2 and u1 < b1*0.5 and c1>o1:
        return ("HAMMER", 80, "HAMMER - Support pe Buyer aa gaye, Reversal upar ki taraf")
    if u1> b1*2 and lw1 < b1*0.5 and c1<o1:
        return ("SHOOTING_STAR", 80, "SHOOTING STAR - Resistance pe Seller aa gaye, Reversal neeche ki taraf")
    if b1>tot1*0.7 and c1>o1:
        return ("MARUBOZU_BULL", 70, "BULLISH MARUBOZU - Poori candle green, Buyer full control me hain")
    if b1>tot1*0.7 and c1<o1:
        return ("MARUBOZU_BEAR", 70, "BEARISH MARUBOZU - Poori candle red, Seller full control me hain")
    if b1<tot1*0.2:
        return ("DOJI", 20, "DOJI - Confusion hai, badi candle ka wait karo")
    if c1>o1:
        return ("BULLISH", 50, "Halki Bullish Candle")
    return ("BEARISH", 50, "Halki Bearish Candle")

def get_news():
    now_utc=datetime.datetime.utcnow()
    now_ist=now_utc+datetime.timedelta(hours=5,minutes=30)
    hour=now_ist.hour
    if hour in [20,21,22,23,0]:
        return ("HIGH_VOLATILITY","NEWS ALERT: Abhi Fed Speaker / High Impact News ka time hai (8 PM - 1 AM). Nayi Entry mat lo.")
    if hour in [12,13]:
        return ("MEDIUM_VOLATILITY","NEWS: Dopahar 12:30 PM UK GDP / US Data ka time hai. Volatility aayegi.")
    return ("NORMAL","NEWS: Koi badi High Impact News abhi nahi hai.")

# ===== SARE CHART PATTERN =====
def detect_pattern(closes, highs, lows):
    if len(closes) < 30:
        return ("NO_PATTERN", 0, "Koi Pattern nahi bana", None)
    c=closes[-30:]; h=highs[-30:]; l=lows[-30:]
    h1=max(h[-30:-15]); h2=max(h[-15:]); l_mid=min(l[-25:-10])
    l1=min(l[-30:-15]); l2=min(l[-15:]); h_mid=max(h[-25:-10])
    if abs(h1-h2)/h1 < 0.003 and (min(h1,h2)-l_mid)/min(h1,h2) > 0.01:
        return ("DOUBLE_TOP", 85, "DOUBLE TOP - 2 baar same Resistance ("+f"{h1:.2f}"+") pe atak ke neeche aaya. SHORT ka strong pattern. Neckline "+f"{l_mid:.2f}"+ " tootne pe tez neeche jayega.", "SHORT")
    if abs(l1-l2)/l1 < 0.003 and (h_mid-max(l1,l2))/max(l1,l2) > 0.01:
        return ("DOUBLE_BOTTOM", 85, "DOUBLE BOTTOM - 2 baar same Support ("+f"{l1:.2f}"+") pe atak ke upar gaya. LONG ka strong pattern. Neckline "+f"{h_mid:.2f}"+ " tootne pe tez upar jayega.", "LONG")
    left_h=max(h[-30:-20]); head_h=max(h[-20:-10]); right_h=max(h[-10:])
    neck=min([min(l[-30:-20]), min(l[-20:-10]), min(l[-10:])])
    if head_h>left_h and head_h>right_h and abs(left_h-right_h)/head_h < 0.01 and (head_h-neck)/head_h > 0.015:
        return ("HEAD_SHOULDER", 90, "HEAD & SHOULDER - Left "+f"{left_h:.2f}"+", Head "+f"{head_h:.2f}"+", Right "+f"{right_h:.2f}"+". Sabse bada SHORT pattern. Neckline "+f"{neck:.2f}"+ " tootne pe bada neeche jayega.", "SHORT")
    left_l=min(l[-30:-20]); head_l=min(l[-20:-10]); right_l=min(l[-10:])
    neck2=max([max(h[-30:-20]), max(h[-20:-10]), max(h[-10:])])
    if head_l<left_l and head_l<right_l and abs(left_l-right_l)/abs(head_l) < 0.01 and (neck2-head_l)/abs(head_l) > 0.015:
        return ("INV_HEAD_SHOULDER", 90, "INVERSE HEAD & SHOULDER - Left "+f"{left_l:.2f}"+", Head "+f"{head_l:.2f}"+", Right "+
