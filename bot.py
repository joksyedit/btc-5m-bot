import requests, os, datetime, time

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# ===== FUND - TOTAL 7000 HI RAHEGA, SAB COIN MILAKE =====
TOTAL_FUND = 7000.0
RISK_PER_TRADE = 0.01  # 1% = 70 Rs
MAX_FUND_PER_TRADE = 0.40  # Ek trade me max 40% bache hue fund se
# =====================================================

# TRADE WALE COIN - Sirf in par Trade / Entry banegi
TRADE_COINS = [
    ("BTCUSDT", "BTC"),
    ("ETHUSDT", "ETH"),
    ("PAXGUSDT", "GOLD"),
    ("SOLUSDT", "SOL"),
]
# SIRF FOLLOW-UP WALE - In par Trade NAHI hoga, sirf price + S/R batayega
WATCH_COINS = [
    ("XRPUSDT", "XRP"),
    ("BNBUSDT", "BNB"),
    ("DOGEUSDT", "DOGE"),
    ("LINKUSDT", "LINK"),
    ("ADAUSDT", "ADA"),
    ("AVAXUSDT", "AVAX"),
]

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
    except Exception as e:
        print("Telegram Error:", e)

def get_json(path):
    bases = ["https://data-api.binance.vision", "https://api.binance.us", "https://api.binance.com"]
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    for base in bases:
        try:
            resp = requests.get(base + path, headers=headers, timeout=15)
            data = resp.json()
            if isinstance(data, dict) and "code" in data:
                continue
            return data
        except Exception as e:
            continue
    return None

def get_ema(closes, period=5):
    ema_list = []
    ema = closes[0]
    k = 2 / (period + 1)
    for c in closes:
        ema = c * k + ema * (1 - k)
        ema_list.append(ema)
    return ema_list

def price_action_text(o, c, h, l, prev_o, prev_c):
    body = abs(c - o)
    upper = h - max(o, c)
    lower = min(o, c) - l
    total = h - l
    if total == 0:
        return "Normal Candle"
    if lower > body * 2 and upper < body * 0.5:
        return "🔨 HAMMER / PIN BAR - Neeche se Buyer aa rahe hain"
    if upper > body * 2 and lower < body * 0.5:
        return "📌 SHOOTING STAR - Upar se Seller aa rahe hain"
    if c > o and prev_c < prev_o and c > prev_o and o < prev_c:
        return "🟢 BULLISH ENGULFING - Bahut Strong LONG"
    if c < o and prev_c > prev_o and c < prev_o and o > prev_c:
        return "🔴 BEARISH ENGULFING - Bahut Strong SHORT"
    if body > total * 0.7:
        return "💪 STRONG BODY - Momentum tez hai"
    if body < total * 0.2:
        return "😶 DOJI - Confusion hai"
    return "🟢 Bullish Candle" if c > o else "🔴 Bearish Candle"

# ===== FUND MANAGER - YAHI SAB MANAGE KAREGA =====
class FundManager:
    def __init__(self, total):
        self.total = total
        self.used = 0.0
        self.trades = {}  # coin -> fund_used
    def available(self):
        return self.total - self.used
    def allocate(self, coin, wanted_fund):
        # Bacha hua fund se hi dega, total se zyada nahi
        avail = self.available()
        if avail <= 0:
            return 0
        # Ek trade me bache hue fund ka max 40% hi dega, taaki dusre coin ke liye bache
        max_for_this = avail * MAX_FUND_PER_TRADE
        # Agar pehla coin hai to thoda zyada de sakta hai, par 3000 se zyada nahi
        # Example: BTC ko 3000 chahiye, avail 7000 hai -> de dega 3000
        # Fir ETH ko chahiye, avail 4000 bacha hai -> 4000 me se hi dega
        give = min(wanted_fund, max_for_this, avail)
        # Agar wanted chota hai to wahi de do, warna max_for_this
        # Pehle coin ke liye wanted ko priority do
        if len(self.trades) == 0:
            give = min(wanted_fund, avail)
        self.used += give
        self.trades[coin] = self.trades.get(coin, 0) + give
        return give
    def summary(self):
        s = f"💰 TOTAL FUND: {self.total:.0f} Rs | Used: {self.used:.0f} Rs | Bacha: {self.available():.0f} Rs\n"
        for k, v in self.trades.items():
            s += f"  - {k}: {v:.0f} Rs use hua\n"
        return s

def check_sr_alert(symbol, display, fund_mgr):
    # 1H timeframe pe S/R check - Price S/R ke paas gaya kya?
    try:
        r = get_json(f"/api/v3/klines?symbol={symbol}&interval=1h&limit=100")
        if not isinstance(r, list) or len(r) < 20:
            return None
        closes = [float(x[4]) for x in r]
        highs = [float(x[2]) for x in r]
        lows = [float(x[3]) for x in r]
        price = closes[-1]
        # S/R - Pichle 100 ka
        sup1 = max([x for x in lows[-30:] if x < price], default=min(lows[-20:]))
        res1 = min([x for x in highs[-30:] if x > price], default=max(highs[-20:]))
        sup2 = min(lows)
        res2 = max(highs)
        # Price Action last candle
        last_o = float(r[-1][1]); last_c = float(r[-1][4]); last_h = float(r[-1][2]); last_l = float(r[-1][3])
        prev_o = float(r[-2][1]); prev_c = float(r[-2][4])
        pa = price_action_text(last_o, last_c, last_h, last_l, prev_o, prev_c)
        ema5 = get_ema(closes, 5)[-1]

        # S/R ke 0.3% ke andar hai kya?
        dist_sup = abs(price - sup1) / price if price else 1
        dist_res = abs(price - res1) / price if price else 1
        alert = None
        if dist_sup < 0.003:
            alert = f"🔥🔥 S/R ALERT - {display} SUPPORT PE AA GAYA! 🔥🔥\nPrice: {price:.2f}\nSupport: {sup1:.2f} (Distance {dist_sup*100:.2f}%) | Dusra Support: {sup2:.2f}\nResistance: {res1:.2f}\n📊 Price Action: {pa}\n5 EMA: {ema5:.2f} | Price 5 EMA se {'upar' if price > ema5 else 'neeche'} hai\n📌 Plan: Support pe Hammer / Bullish Engulfing bane to LONG, Support toot ke neeche band ho to SHORT\n{fund_mgr.summary()}"
        elif dist_res < 0.003:
            alert = f"🔥🔥 S/R ALERT - {display} RESISTANCE PE AA GAYA! 🔥🔥\nPrice: {price:.2f}\nResistance: {res1:.2f} (Distance {dist_res*100:.2f}%) | Dusri Resistance: {res2:.2f}\nSupport: {sup1:.2f}\n📊 Price Action: {pa}\n5 EMA: {ema5:.2f} | Price 5 EMA se {'upar' if price > ema5 else 'neeche'} hai\n📌 Plan: Resistance pe Shooting Star / Bearish Engulfing bane to SHORT, Resistance toot ke upar band ho to LONG\n{fund_mgr.summary()}"
        return alert
    except Exception as e:
        return None

def full_analysis(symbol, display, interval, label, fund_mgr, is_trade_coin=True):
    try:
        r = get_json(f"/api/v3/klines?symbol={symbol}&interval={interval}&limit=100")
        if not isinstance(r, list) or len(r) < 20:
            return f"{display} {label}: Data nahi mila"
        closes = [float(x[4]) for x in r]
        highs = [float(x[2]) for x in r]
        lows = [float(x[3]) for x in r]
        price = closes[-1]
        ema5 = get_ema(closes, 5)[-1]
        ema20 = get_ema(closes, 20)[-1]
        sup1 = max([x for x in lows[-30:] if x < price], default=min(lows[-20:]))
        sup2 = min(lows)
        res1 = min([x for x in highs[-30:] if x > price], default=max(highs[-20:]))
        res2 = max(highs)
        last_o = float(r[-1][1]); last_c = float(r[-1][4]); last_h = float(r[-1][2]); last_l = float(r[-1][3])
        prev_o = float(r[-2][1]); prev_c = float(r[-2][4])
        pa = price_action_text(last_o, last_c, last_h, last_l, prev_o, prev_c)
        if price > ema5 and ema5 > ema20:
            trend = "🟢 UPTREND"; bias = "LONG"
        elif price < ema5 and ema5 < ema20:
            trend = "🔴 DOWNTREND"; bias = "SHORT"
        else:
            trend = "🟡 SIDEWAYS"; bias = "LONG" if price > ema5 else "SHORT"
        # Entry Plan
        if bias == "LONG":
            entry = last_h; sl = last_l
        else:
            entry = last_l; sl = last_h
        risk = abs(entry - sl) if entry != sl else price * 0.005
        tp1 = entry + risk if bias == "LONG" else entry - risk
        tp2 = entry + risk*2 if bias == "LONG" else entry - risk*2
        # Fund - Bache hue fund se hi allocate hoga
        if is_trade_coin:
            risk_amt_wanted = TOTAL_FUND * RISK_PER_TRADE
            qty_wanted = risk_amt_wanted / risk if risk else 0
            fund_wanted = qty_wanted * entry
            fund_used = fund_mgr.allocate(display, fund_wanted)
            qty = fund_used / entry if entry else 0
            risk_amt = qty * risk if qty else 0
            fund_text = f"💰 Fund Used Is Trade Me: {fund_used:.0f} Rs | Bacha: {fund_mgr.available():.0f} Rs / {TOTAL_FUND:.0f} Rs | Lot: {qty:.4f} | Risk: {risk_amt:.0f} Rs | TP1 Profit: +{risk_amt:.0f} Rs | TP2: +{risk_amt*2:.0f} Rs"
            plan_text = f"📌 Entry Plan ({bias}): Entry {entry:.2f} | SL {sl:.2f} | TP1 {tp1:.2f} | TP2 {tp2:.2f}\nTP1 milte hi SL Entry pe Trail ho jayega"
        else:
            fund_text = "👀 SIRF FOLLOW-UP - Is par Trade Nahi Hoga, Fund Use Nahi Hoga"
            plan_text = f"📌 Follow-Up Only: Entry {entry:.2f} | SL {sl:.2f} | TP1 {tp1:.2f} - Sirf dekhna hai, trade nahi lena"
        text = f"""--- {display} - {label} {'[TRADE]' if is_trade_coin else '[WATCH ONLY]'} ---
Price: {price:.2f} | Trend: {trend} | Bias: {bias}
5 EMA: {ema5:.2f} | 20 EMA: {ema20:.2f}
📊 Price Action: {pa}
🛡️ Support: S1 {sup1:.2f} | S2 {sup2:.2f}
🚧 Resistance: R1 {res1:.2f} | R2 {res2:.2f}
{fund_text}
{plan_text}
"""
        return text
    except Exception as e:
        return f"{display} {label} Error: {e}"

# ===== MAIN =====
try:
    now_utc = datetime.datetime.utcnow()
    now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    hour = now_ist.hour
    minute = now_ist.minute
    fund_mgr = FundManager(TOTAL_FUND)

    # STEP 1 - SABSE PEHLE S/R ALERT CHECK KARO - Har run me, ghante ka wait nahi
    sr_alerts = []
    for sym, disp in TRADE_COINS + WATCH_COINS:
        a = check_sr_alert(sym, disp, fund_mgr)
        if a:
            sr_alerts.append(a)
    if sr_alerts:
        msg = "🔥🔥 SUPPORT / RESISTANCE ALERT - PRICE S/R PE AA GAYA! 🔥🔥\n\n" + "\n\n".join(sr_alerts)
        print(msg); send(msg)
        # S/R Alert aaya to uske baad Full Analysis nahi bhejna, taaki double message na jaye
        # Agar S/R Alert hi chahiye to yahan se return kar do
    # STEP 2 - TIME KE HISAB SE FULL ANALYSIS
    elif hour == 9 and minute < 10:
        msg = f"📅 DAILY FULL ANALYSIS - {now_ist.strftime('%d %b %Y, %I:%M %p')} IST\n1D - Trade: BTC ETH GOLD SOL | Watch: XRP BNB DOGE LINK ADA AVAX\n\n"
        for sym, disp in TRADE_COINS:
            msg += full_analysis(sym, disp, "1d", "1 DAY", fund_mgr, True) + "\n"
        for sym, disp in WATCH_COINS:
            msg += full_analysis(sym, disp, "1d", "1 DAY", fund_mgr, False) + "\n"
        msg += f"\n{fund_mgr.summary()}\n--- 1D ka matlab: Aaj ka bada trend yehi hai, iske against trade mat lena ---"
        print(msg); send(msg)
    elif hour in [1, 5, 9, 13, 17, 21] and minute < 10:
        msg = f"📊 4H FULL ANALYSIS - {now_ist.strftime('%I:%M %p')} IST\n4H - Trade: BTC ETH GOLD SOL\n\n"
        for sym, disp in TRADE_COINS:
            msg += full_analysis(sym, disp, "4h", "4 HOUR", fund_mgr, True) + "\n"
        msg += f"\n{fund_mgr.summary()}"
        print(msg); send(msg)
    elif minute < 10:
        msg = f"🕐 1H FULL ANALYSIS - {now_ist.strftime('%I:%M %p')} IST\n1H - Trade: BTC ETH GOLD SOL | Watch: XRP BNB DOGE LINK ADA AVAX\n\n"
        for sym, disp in TRADE_COINS:
            msg += full_analysis(sym, disp, "1h", "1 HOUR", fund_mgr, True) + "\n"
        # Watch wale - chhota follow-up
        for sym, disp in WATCH_COINS:
            msg += full_analysis(sym, disp, "1h", "1 HOUR", fund_mgr, False) + "\n"
        msg += f"\n{fund_mgr.summary()}\n--- 1H ka matlab: Is ghante ka Entry Plan yehi hai ---"
        print(msg); send(msg)
    else:
        print("Is run me koi Full Analysis nahi - sirf S/R Alert check hua")
except Exception as e:
    print("Error:", e)
    send(f"Bot Error: {e}")
