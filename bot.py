import requests, os, datetime, time, json

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

TOTAL_FUND = 7000.0
RISK_PER_TRADE = 0.01
BASE_LEVERAGE = 10  # Default 10x

# ===== SIRF 3 COIN - BAAKI SAB HATA DIYE =====
TRADE_COINS = [
    ("BTCUSDT", "BTC"),
    ("ETHUSDT", "ETH"),
    ("PAXGUSDT", "GOLD"),
]
# =============================================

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

def price_action_detail(o, c, h, l, prev_o, prev_c):
    body = abs(c - o)
    upper = h - max(o, c)
    lower = min(o, c) - l
    total = h - l
    if total == 0:
        return "Normal", 0, "Normal Candle"
    # Score - Kitna strong signal hai, isi se Leverage badhega
    if c > o and prev_c < prev_o and c > prev_o and o < prev_c:
        return "BULLISH_ENGULFING", 90, "🟢 BULLISH ENGULFING - Bahut Strong LONG, Buyer ne pura control le liya"
    if c < o and prev_c > prev_o and c < prev_o and o > prev_c:
        return "BEARISH_ENGULFING", 90, "🔴 BEARISH ENGULFING - Bahut Strong SHORT, Seller ne pura control le liya"
    if lower > body * 2 and upper < body * 0.5 and c > o:
        return "HAMMER", 80, "🔨 HAMMER - Support pe Buyer aa gaye, Reversal upar ki taraf"
    if upper > body * 2 and lower < body * 0.5 and c < o:
        return "SHOOTING_STAR", 80, "📌 SHOOTING STAR - Resistance pe Seller aa gaye, Reversal neeche ki taraf"
    if body > total * 0.7:
        return "STRONG_BODY", 70, "💪 STRONG BODY - Momentum tez hai, trend continue hoga"
    if body < total * 0.2:
        return "DOJI", 20, "😶 DOJI - Confusion hai, Entry mat lo"
    if c > o:
        return "BULLISH", 50, "🟢 Halki Bullish Candle"
    return "BEARISH", 50, "🔴 Halki Bearish Candle"

# ===== LIVE NEWS KA ASAR - News ko analyse karke Entry rokega / banayega =====
def get_news_impact():
    # Simple News Impact - Abhi ke liye CryptoPanic / Binance se nahi, manual rule + Economic Calendar check
    # Tum chaaho to yahan apna News API daal sakte ho, abhi ke liye ye logic hai:
    # Agar abhi Fed / CPI / FOMC ka time hai to HIGH VOLATILITY, Entry rokega
    try:
        now_utc = datetime.datetime.utcnow()
        now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
        hour = now_ist.hour
        # Fed Speaker time - 8 PM - 1 AM ke beech High Volatility
        if hour in [20, 21, 22, 23, 0]:
            return "HIGH_VOLATILITY", "⚠️ NEWS ALERT: Abhi Fed Speaker / High Impact News ka time hai (8 PM - 1 AM). Nayi Entry mat lo, purani trade me SL tight rakho."
        # UK GDP / US Data time - 12:30 PM - 2 PM
        if hour in [12, 13]:
            return "MEDIUM_VOLATILITY", "📰 NEWS: Dopahar 12:30 PM UK GDP / US Data ka time hai. Volatility aayegi, S/R pe hi Entry lo."
        return "NORMAL", "📰 NEWS: Koi badi High Impact News abhi nahi hai. Normal trade le sakte ho."
    except:
        return "NORMAL", "News check nahi hua"

# ===== PAPER TRADING MANAGER - HUMAN JAISA =====
class PaperTrader:
    def __init__(self, total):
        self.total = total
        self.balance = total
        self.used = 0.0
        self.open_trades = {}  # coin -> trade dict
        self.today_trades = [] # Aaj ke band hue trade
        self.daily_pnl = 0.0
        self.win = 0
        self.loss = 0

    def available(self):
        return self.total - self.used

    def decide_leverage(self, pa_score, trend_strong, sr_touch, news_status):
        # HUMAN JAISA LEVERAGE SYSTEM
        # Base 10x hai, par strong signal pe badha dega
        lev = BASE_LEVERAGE
        reason = []
        if pa_score >= 90:
            lev = 20
            reason.append("Engulfing jaisa Strong Signal hai isliye Leverage 10x -> 20x")
        elif pa_score >= 80:
            lev = 15
            reason.append("Hammer / Shooting Star jaisa Strong Reversal hai isliye Leverage 10x -> 15x")
        elif pa_score >= 70:
            lev = 12
            reason.append("Strong Body Momentum hai isliye Leverage 10x -> 12x")
        else:
            reason.append("Normal Signal hai isliye Leverage 10x hi rakha")
        if trend_strong and sr_touch:
            lev = min(lev + 5, 25)
            reason.append("Trend + S/R dono saath me hain isliye +5x aur badhaya")
        if news_status == "HIGH_VOLATILITY":
            lev = 5  # News me risk kam karo - Human jaisa
            reason.append("⚠️ High Volatility News hai isliye Leverage ghata ke 5x kiya - Risk kam karne ke liye")
        return lev, " | ".join(reason)

    def open_trade(self, coin, side, entry, sl, tp1, tp2, qty, fund_used, lev, lev_reason, pa_text, sr_level, news_text):
        if coin in self.open_trades:
            return f"{coin} ka trade pehle se khula hai, naya nahi lunga"
        self.used += fund_used
        trade = {
            "coin": coin, "side": side, "entry": entry, "sl": sl, "tp1": tp1, "tp2": tp2,
            "qty": qty, "fund_used": fund_used, "lev": lev, "lev_reason": lev_reason,
            "pa_text": pa_text, "sr_level": sr_level, "news_text": news_text,
            "status": "OPEN", "trail_done": False,
            "time": datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
        }
        self.open_trades[coin] = trade
        return f"""📈 PAPER TRADE OPEN - {coin} {side} - {lev}x LEVERAGE
Entry: {entry:.2f} | SL: {sl:.2f} | TP1: {tp1:.2f} | TP2: {tp2:.2f}
Fund Used: {fund_used:.0f} Rs | Bacha: {self.available():.0f} Rs / {self.total:.0f} Rs | Qty: {qty:.4f}
Leverage Reason: {lev_reason}
📊 Price Action: {pa_text}
🛡️ S/R Level: {sr_level:.2f} pe price aake react kiya tabhi Entry li
{news_text}
"""

    def check_open_trades(self, coin, price):
        # Har run me check karega - SL laga, TP1 laga, TP2 laga?
        if coin not in self.open_trades:
            return None
        t = self.open_trades[coin]
        side = t["side"]
        msg = None
        # LONG trade
        if side == "LONG":
            if price <= t["sl"]:
                # SL Hit - Loss
                loss_per_coin = t["entry"] - t["sl"]
                loss = loss_per_coin * t["qty"] * t["lev"] / t["lev"]  # Paper me simple: qty * loss
                # Real calculation: fund_used / entry * loss_per_coin * lev? Nahi, simple rakha hai - qty * loss
                # Leverage se profit/loss badhega, isliye lev se multiply
                # Yahan qty already leverage ke hisaab se hai, isliye direct
                pnl = - (loss_per_coin * t["qty"])
                # Leverage ke hisaab se margin se pnl - Simplified: Risk amount hi loss hai
                pnl = - (self.total * 0.01) * (t["lev"] / 10)  # 10x pe 70 Rs, 20x pe 140 Rs risk
                reason = self.analyze_fail(t, price, "SL_HIT")
                msg = f"❌ PAPER TRADE FAIL - {coin} LONG - SL HIT\nEntry: {t['entry']:.2f} | SL: {t['sl']:.2f} | Exit: {price:.2f}\nLoss: {pnl:.0f} Rs | Leverage: {t['lev']}x\nFail Reason: {reason}\n{self._close(t, pnl, 'LOSS', reason)}"
            elif price >= t["tp1"] and not t["trail_done"]:
                # TP1 Hit - SL ko Entry pe Trail karo - Human jaisa
                t["sl"] = t["entry"]
                t["trail_done"] = True
                pnl_partial = (self.total * 0.01) * (t["lev"] / 10)
                msg = f"✅ TP1 HIT - {coin} LONG - SL TRAIL HO GAYA\nPrice: {price:.2f} | TP1: {t['tp1']:.2f} hit hua\nProfit Book: +{pnl_partial:.0f} Rs (Half)\n🔒 SL ab Entry {t['entry']:.2f} pe Trail ho gaya - Ab trade Risk Free hai, Loss nahi hoga\nTP2 ka wait karo: {t['tp2']:.2f}"
            elif price >= t["tp2"]:
                pnl = (self.total * 0.01) * 2 * (t["lev"] / 10)
                msg = f"🎉 PAPER TRADE WIN - {coin} LONG - TP2 HIT\nEntry: {t['entry']:.2f} | TP2: {t['tp2']:.2f} | Exit: {price:.2f}\nProfit: +{pnl:.0f} Rs | Leverage: {t['lev']}x\n{self._close(t, pnl, 'WIN', 'TP2 hit, Trend + Price Action + S/R sab sahi tha')}"
        else: # SHORT
            if price >= t["sl"]:
                pnl = - (self.total * 0.01) * (t["lev"] / 10)
                reason = self.analyze_fail(t, price, "SL_HIT")
                msg = f"❌ PAPER TRADE FAIL - {coin} SHORT - SL HIT\nEntry: {t['entry']:.2f} | SL: {t['sl']:.2f} | Exit: {price:.2f}\nLoss: {pnl:.0f} Rs | Leverage: {t['lev']}x\nFail Reason: {reason}\n{self._close(t, pnl, 'LOSS', reason)}"
            elif price <= t["tp1"] and not t["trail_done"]:
                t["sl"] = t["entry"]
                t["trail_done"] = True
                pnl_partial = (self.total * 0.01) * (t["lev"] / 10)
                msg = f"✅ TP1 HIT - {coin} SHORT - SL TRAIL HO GAYA\nPrice: {price:.2f} | TP1: {t['tp1']:.2f} hit hua\nProfit Book: +{pnl_partial:.0f} Rs (Half)\n🔒 SL ab Entry {t['entry']:.2f} pe Trail ho gaya - Ab trade Risk Free hai\nTP2 ka wait karo: {t['tp2']:.2f}"
            elif price <= t["tp2"]:
                pnl = (self.total * 0.01) * 2 * (t["lev"] / 10)
                msg = f"🎉 PAPER TRADE WIN - {coin} SHORT - TP2 HIT\nEntry: {t['entry']:.2f} | TP2: {t['tp2']:.2f} | Exit: {price:.2f}\nProfit: +{pnl:.0f} Rs | Leverage: {t['lev']}x\n{self._close(t, pnl, 'WIN', 'TP2 hit, Trend + Price Action + S/R sab sahi tha')}"
        return msg

    def _close(self, t, pnl, result, reason):
        self.used -= t["fund_used"]
        self.balance += pnl
        self.daily_pnl += pnl
        if result == "WIN":
            self.win += 1
        else:
            self.loss += 1
        self.today_trades.append({"coin": t["coin"], "side": t["side"], "entry": t["entry"], "pnl": pnl, "result": result, "reason": reason, "lev": t["lev"], "pa": t["pa_text"]})
        del self.open_trades[t["coin"]]
        return f"Balance: {self.balance:.0f} Rs | Aaj ka P&L: {self.daily_pnl:+.0f} Rs | Win: {self.win} | Loss: {self.loss}"

    def analyze_fail(self, t, exit_price, how):
        # Fail kyun hua - Analysis karke batayega
        if "NEWS" in t["news_text"] or "High Volatility" in t["news_text"]:
            return "News ke wajah se fail hua - High Volatility News me price ulta chala gaya, S/R toot gaya. Agli baar News time me Entry mat lo."
        if "HAMMER" in t["pa_text"] or "ENGULFING" in t["pa_text"]:
            return "Price Action fail hua - Hammer / Engulfing banne ke baad bhi Buyer/Seller tik nahi paye, S/R level toot gaya. S/R fake breakout tha."
        return "S/R level toot gaya - Support/Resistance hold nahi kar paya, Trend ulta ho gaya. S/R ke neeche/upar candle band hote hi nikal jana chahiye tha."

    def daily_report(self):
        if not self.today_trades:
            return "📊 DAILY PAPER TRADING REPORT - Aaj koi trade band nahi hua.\nOpen Trade: " + str(list(self.open_trades.keys()))
        total = len(self.today_trades)
        wins = [x for x in self.today_trades if x["result"] == "WIN"]
        losses = [x for x in self.today_trades if x["result"] == "LOSS"]
        msg = f"""📊📊 DAILY PAPER TRADING REPORT - AAJ KA HISAB 📊📊
Total Trade: {total} | Win: {len(wins)} | Loss: {len(losses)} | Win Rate: {len(wins)/total*100:.0f}%
Total Profit: +{sum([x['pnl'] for x in wins]):.0f} Rs
Total Loss: {sum([x['pnl'] for x in losses]):.0f} Rs
Net P&L: {self.daily_pnl:+.0f} Rs
Balance: {self.balance:.0f} Rs / {self.total:.0f} Rs

--- KAUN SI TRADE CHALI ---
"""
        for x in wins:
            msg += f"✅ {x['coin']} {x['side']} {x['lev']}x - +{x['pnl']:.0f} Rs - {x['reason']}\n"
        msg += "\n--- KAUN SI TRADE FAIL HUYI AUR KYUN ---\n"
        for x in losses:
            msg += f"❌ {x['coin']} {x['side']} {x['lev']}x - {x['pnl']:.0f} Rs - Fail Reason: {x['reason']}\n"
        msg += "\n--- KAL KE LIYE SEEKH ---\n"
        if len(losses) > len(wins):
            msg += "Aaj zyada trade fail huye - Kal News time me Entry mat lo, sirf Strong Engulfing / Hammer pe hi Entry lo, S/R tootne pe turant nikal jao."
        else:
            msg += "Aaj system sahi chala - Wahi strategy kal bhi rakho, Leverage sirf Strong Signal pe hi badhao."
        return msg

# ===== S/R + PRICE ACTION + NEWS SE ENTRY BANANE WALA FUNCTION =====
def check_sr_and_make_trade(symbol, display, trader):
    try:
        r = get_json(f"/api/v3/klines?symbol={symbol}&interval=1h&limit=100")
        if not isinstance(r, list) or len(r) < 20:
            return None
        closes = [float(x[4]) for x in r]
        highs = [float(x[2]) for x in r]
        lows = [float(x[3]) for x in r]
        price = closes[-1]
        ema5 = get_ema(closes, 5)[-1]
        ema20 = get_ema(closes, 20)[-1]
        sup1 = max([x for x in lows[-30:] if x < price], default=min(lows[-20:]))
        res1 = min([x for x in highs[-30:] if x > price], default=max(highs[-20:]))
        sup2 = min(lows); res2 = max(highs)
        last_o = float(r[-1][1]); last_c = float(r[-1][4]); last_h = float(r[-1][2]); last_l = float(r[-1][3])
        prev_o = float(r[-2][1]); prev_c = float(r[-2][4])
        pa_type, pa_score, pa_text = price_action_detail(last_o, last_c, last_h, last_l, prev_o, prev_c)
        trend_strong = (price > ema5 and ema5 > ema20) or (price < ema5 and ema5 < ema20)
        news_status, news_text = get_news_impact()

        # Pehle purane open trade ka SL / TP check karo
        check_msg = trader.check_open_trades(display, price)
        if check_msg:
            return check_msg

        # S/R pe price aaya kya? - 0.3% ke andar
        dist_sup = abs(price - sup1) / price
        dist_res = abs(price - res1) / price
        at_sr = None
        sr_level = None
        side = None
        if dist_sup < 0.003:
            at_sr = "SUPPORT"; sr_level = sup1
        elif dist_res < 0.003:
            at_sr = "RESISTANCE"; sr_level = res1
        if not at_sr:
            return None

        # S/R pe aaya, par Price Action kya keh raha hai? - Usse hi Entry banegi
        # SUPPORT pe Hammer / Bullish Engulfing aaya to LONG, warna sirf Alert
        # RESISTANCE pe Shooting Star / Bearish Engulfing aaya to SHORT, warna sirf Alert
        if at_sr == "SUPPORT" and pa_type in ["HAMMER", "BULLISH_ENGULFING", "STRONG_BODY"] and last_c > last_o:
            side = "LONG"; entry = last_h; sl = last_l
        elif at_sr == "RESISTANCE" and pa_type in ["SHOOTING_STAR", "BEARISH_ENGULFING", "STRONG_BODY"] and last_c < last_o:
            side = "SHORT"; entry = last_l; sl = last_h
        else:
            # S/R pe aaya par Price Action confirm nahi hua - Sirf Alert, Entry nahi
            return f"""🔥 S/R ALERT - {display} {at_sr} PE AA GAYA, PAR ENTRY NAHI LI 🔥
Price: {price:.2f} | {at_sr}: {sr_level:.2f} (Distance {min(dist_sup, dist_res)*100:.2f}%)
📊 Price Action: {pa_text}
📌 Reason: S/R pe price aaya hai par Price Action ne confirm nahi kiya. Hammer / Engulfing banne ka wait karo, jaldi Entry mat lo.
{news_text}
"""
        # Entry confirm ho gayi - Leverage decide karo Human jaisa
        risk = abs(entry - sl) if entry != sl else price * 0.005
        tp1 = entry + risk if side == "LONG" else entry - risk
        tp2 = entry + risk*2 if side == "LONG" else entry - risk*2
        lev, lev_reason = trader.decide_leverage(pa_score, trend_strong, True, news_status)
        # Fund - Bache hue fund se hi, 7000 se zyada nahi
        avail = trader.available()
        if avail <= 0:
            return f"⚠️ {display} Entry mili par Fund khatam hai - Bacha: {avail:.0f} Rs"
        # 10x leverage me fund kam lagega, isliye fund_used = (qty * entry) / lev
        # Simple: Risk 70 Rs ke hisaab se qty nikalo
        risk_amt = TOTAL_FUND * 0.01 * (lev / 10)  # 10x pe 70, 20x pe 140
        qty = risk_amt / risk if risk else 0
        fund_used = (qty * entry) / lev
        # Agar fund_used bache hue se zyada hai to bache hue me adjust karo
        if fund_used > avail * 0.4 and len(trader.open_trades) > 0:
            fund_used = avail * 0.4
            qty = fund_used * lev / entry if entry else 0
        # News High Volatility hai to Entry rok do - Human jaisa
        if news_status == "HIGH_VOLATILITY" and pa_score < 90:
            return f"""🔥 S/R ALERT - {display} {at_sr} PE HAI + STRONG SIGNAL BHI HAI, PAR NEWS KE WAJAH SE ENTRY ROKI 🔥
Price: {price:.2f} | {at_sr}: {sr_level:.2f}
📊 Price Action: {pa_text}
{news_text}
📌 Human jaisa decision: News time me Entry lena risky hai, isliye Entry nahi li. News khatam hone ke baad fir Entry banegi.
"""
        # Trade Open karo
        alert = f"""🔥🔥 S/R + PRICE ACTION + NEWS - ENTRY CONFIRM 🔥🔥
{display} {at_sr} ({sr_level:.2f}) pe aake {pa_text}
Trend: {'UPTREND' if price > ema5 else 'DOWNTREND'} | 5 EMA: {ema5:.2f} | 20 EMA: {ema20:.2f}
{news_text}
"""
        trade_msg = trader.open_trade(display, side, entry, sl, tp1, tp2, qty, fund_used, lev, lev_reason, pa_text, sr_level, news_text)
        return alert + "\n" + trade_msg
    except Exception as e:
        return None

def full_analysis(symbol, display, interval, label, trader):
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
        _, _, pa_text = price_action_detail(last_o, last_c, last_h, last_l, prev_o, prev_c)
        news_status, news_text = get_news_impact()
        trend = "🟢 UPTREND" if price > ema5 and ema5 > ema20 else "🔴 DOWNTREND" if price < ema5 and ema5 < ema20 else "🟡 SIDEWAYS"
        return f"""--- {display} - {label} [TRADE] ---
Price: {price:.2f} | Trend: {trend}
5 EMA: {ema5:.2f} | 20 EMA: {ema20:.2f}
📊 Price Action: {pa_text}
🛡️ Support: S1 {sup1:.2f} | S2 {sup2:.2f}
🚧 Resistance: R1 {res1:.2f} | R2 {res2:.2f}
{news_text}
Open Trade: {trader.open_trades.get(display, {}).get('side', 'Koi nahi')} | Balance: {trader.balance:.0f} Rs | Bacha Fund: {trader.available():.0f} Rs
"""
    except Exception as e:
        return f"{display} {label} Error: {e}"

# ===== MAIN =====
try:
    now_utc = datetime.datetime.utcnow()
    now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    hour = now_ist.hour
    minute = now_ist.minute
    trader = PaperTrader(TOTAL_FUND)

    # STEP 1 - HAR RUN ME S/R + PAPER TRADE CHECK - Ye sabse important hai
    sr_msgs = []
    for sym, disp in TRADE_COINS:
        m = check_sr_and_make_trade(sym, disp, trader)
        if m:
            sr_msgs.append(m)
    if sr_msgs:
        msg = "\n\n".join(sr_msgs)
        print(msg); send(msg)
        # S/R pe kuch hua to us run me Full Analysis mat bhejo, double na ho
    # STEP 2 - DAILY REPORT - Raat 11:30 PM pe din ka hisab
    elif hour == 23 and minute < 10:
        msg = trader.daily_report()
        print(
