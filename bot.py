import requests, os, datetime, time

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# ===== TUMHARA FUND - YAHAN SE CHANGE KAR SAKTE HO =====
TOTAL_FUND = 7000.0  # Total Fund 7000 Rs
RISK_PER_TRADE = 0.01  # Har trade me 1% risk = 70 Rs
MAX_FUND_PER_TRADE = 0.30  # Ek trade me max 30% fund = 2100 Rs
# =====================================================

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        r = requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
        print("Telegram Sent:", r.status_code)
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

def get_ema(closes):
    ema_list = []
    ema = closes[0]
    k = 2 / (5 + 1)
    for c in closes:
        ema = c * k + ema * (1 - k)
        ema_list.append(ema)
    return ema_list

def get_support_resistance(r):
    # Pichli 50 candles se Support / Resistance nikalo
    highs = [float(x[2]) for x in r]
    lows = [float(x[3]) for x in r]
    # Sabse bada High = Resistance, Sabse chota Low = Support
    res = max(highs)
    sup = min(lows)
    # Recent Swing - Pichli 10 candles ka High/Low bhi
    recent_res = max(highs[-10:])
    recent_sup = min(lows[-10:])
    return sup, res, recent_sup, recent_res

def price_action_analysis(sig_o, sig_c, sig_h, sig_l, prev_o, prev_c):
    # Price Action khud check karega
    body = abs(sig_c - sig_o)
    upper_wick = sig_h - max(sig_o, sig_c)
    lower_wick = min(sig_o, sig_c) - sig_l
    total_range = sig_h - sig_l
    if total_range == 0:
        return "Normal Candle"
    # Hammer / Pin Bar
    if lower_wick > body * 2 and upper_wick < body * 0.5:
        return "🔨 HAMMER / PIN BAR - Strong Reversal, Entry Pakki Hai"
    if upper_wick > body * 2 and lower_wick < body * 0.5:
        return "📌 SHOOTING STAR / PIN BAR - Reversal, Dhyaan Se Entry Lo"
    # Engulfing
    if sig_c > sig_o and prev_c < prev_o and sig_c > prev_o and sig_o < prev_c:
        return "🟢 BULLISH ENGULFING - Bahut Strong LONG Signal"
    if sig_c < sig_o and prev_c > prev_o and sig_c < prev_o and sig_o > prev_c:
        return "🔴 BEARISH ENGULFING - Bahut Strong SHORT Signal"
    if body > total_range * 0.7:
        return "💪 STRONG BODY Candle - Momentum Tez Hai"
    if body < total_range * 0.2:
        return "😶 DOJI - Confusion Hai, Entry Thodi Risky Hai"
    return "Normal Candle - 5 EMA Rule Se Entry Lo"

def check_coin(symbol, display, fund_state):
    try:
        r = get_json(f"/api/v3/klines?symbol={symbol}&interval=5m&limit=50")
        if not isinstance(r, list) or len(r) < 10:
            return None
        closes = [float(x[4]) for x in r]
        price = closes[-1]
        ema_list = get_ema(closes)

        # Support / Resistance
        sup, res, recent_sup, recent_res = get_support_resistance(r)

        # ===== PAPER TRADING + TRAILING SL + FUND MANAGEMENT =====
        balance = fund_state["balance"]
        wins = 0; losses = 0; open_trade = None
        total_profit = 0; total_loss = 0
        i = 6
        while i < len(r) - 1:
            sig_o = float(r[i][1]); sig_c = float(r[i][4]); sig_h = float(r[i][2]); sig_l = float(r[i][3])
            sig_ema = ema_list[i]
            trig_h = float(r[i+1][2]); trig_l = float(r[i+1][3])
            side = None; entry = 0; sl = 0; tp1 = 0; tp2 = 0
            if sig_c < sig_ema and sig_c > sig_o and trig_h > sig_h:
                side = "LONG"; entry = sig_h; sl = sig_l; tp1 = entry + (entry - sl); tp2 = entry + (entry - sl)*2
            elif sig_c > sig_ema and sig_c < sig_o and trig_l < sig_l:
                side = "SHORT"; entry = sig_l; sl = sig_h; tp1 = entry - (sl - entry); tp2 = entry - (sl - entry)*2
            if side:
                # Lot Size Nikalo - Risk 70 Rs
                risk_amt = TOTAL_FUND * RISK_PER_TRADE  # 70 Rs
                risk_per_coin = abs(entry - sl)
                if risk_per_coin == 0:
                    i += 1; continue
                qty = risk_amt / risk_per_coin
                fund_used = qty * entry
                max_allowed = TOTAL_FUND * MAX_FUND_PER_TRADE
                if fund_used > max_allowed:
                    qty = max_allowed / entry
                    fund_used = max_allowed
                    risk_amt = qty * risk_per_coin

                # Trailing SL Logic
                result = "OPEN"; pnl = 0; trail_msg = ""
                current_sl = sl
                tp1_hit = False
                for j in range(i+2, len(r)):
                    h = float(r[j][2]); l = float(r[j][3])
                    if side == "LONG":
                        if not tp1_hit and h >= tp1:
                            tp1_hit = True
                            current_sl = entry  # TP1 milte hi SL Entry pe
                            trail_msg = "TP1 Hit -> SL Entry Pe Trail Hua"
                        if tp1_hit and h >= tp2:
                            result = "TP2"; pnl = risk_amt * 2; break
                        if l <= current_sl:
                            if tp1_hit:
                                result = "TRAIL SL"; pnl = 0  # Breakeven pe nikla
                            else:
                                result = "SL"; pnl = -risk_amt
                            break
                    else:
                        if not tp1_hit and l <= tp1:
                            tp1_hit = True
                            current_sl = entry
                            trail_msg = "TP1 Hit -> SL Entry Pe Trail Hua"
                        if tp1_hit and l <= tp2:
                            result = "TP2"; pnl = risk_amt * 2; break
                        if h >= current_sl:
                            if tp1_hit:
                                result = "TRAIL SL"; pnl = 0
                            else:
                                result = "SL"; pnl = -risk_amt
                            break
                if result == "TP2":
                    wins += 1; balance += pnl; total_profit += pnl
                elif result == "SL":
                    losses += 1; balance += pnl; total_loss += abs(pnl)
                elif result == "TRAIL SL":
                    wins += 1  # Breakeven ko Win me count nahi karte, par Loss bhi nahi
                    balance += pnl
                else:
                    open_trade = f"{side} @ {entry:.2f} SL {current_sl:.2f} TP1 {tp1:.2f} TP2 {tp2:.2f} | Lot {qty:.4f} | Fund Used {fund_used:.0f} Rs | Risk {risk_amt:.0f} Rs"
                i += 2
            else:
                i += 1

        # ===== LIVE ENTRY + SIGNAL =====
        trigger_close_time = int(r[-2][0]) / 1000 + 300
        trigger_age_min = (time.time() - trigger_close_time) / 60

        sig_o = float(r[-3][1]); sig_c = float(r[-3][4]); sig_h = float(r[-3][2]); sig_l = float(r[-3][3])
        sig_ema = ema_list[-3]
        trig_h = float(r[-2][2]); trig_l = float(r[-2][3])
        prev_o = float(r[-4][1]); prev_c = float(r[-4][4])
        risk = abs(sig_h - sig_l)
        is_entry = False
        entry = 0; sl = 0; tp1 = 0; tp2 = 0; side = ""
        pa_text = price_action_analysis(sig_o, sig_c, sig_h, sig_l, prev_o, prev_c)

        if trigger_age_min > 6:
            is_entry = False
            main = f"⏳ OLD ENTRY {display} @ {price:.2f}"
        elif sig_c < sig_ema and sig_c > sig_o and trig_h > sig_h:
            side = "LONG"; entry = sig_h; sl = sig_l; tp1 = entry + risk; tp2 = entry + risk*2
            is_entry = True
        elif sig_c > sig_ema and sig_c < sig_o and trig_l < sig_l:
            side = "SHORT"; entry = sig_l; sl = sig_h; tp1 = entry - risk; tp2 = entry - risk*2
            is_entry = True
        else:
            main = f"⏳ NO ENTRY {display} @ {price:.2f} | EMA {sig_ema:.2f}"

        # Fund Calculation Live Entry Ke Liye
        fund_used = 0; qty = 0; risk_amt = 0
        is_sr_entry = False
        sr_text = ""
        if is_entry:
            risk_amt = TOTAL_FUND * RISK_PER_TRADE
            risk_per_coin = abs(entry - sl) if entry != sl else 1
            qty = risk_amt / risk_per_coin
            fund_used = qty * entry
            max_allowed = TOTAL_FUND * MAX_FUND_PER_TRADE
            if fund_used > max_allowed:
                qty = max_allowed / entry
                fund_used = max_allowed
                risk_amt = qty * risk_per_coin
            # S/R Check - Entry Support/Resistance ke paas hai kya? (0.3% ke andar)
            if abs(entry - sup)/entry < 0.003 or abs(entry - recent_sup)/entry < 0.003:
                is_sr_entry = True
                sr_text = f"🔥 SUPPORT PE ENTRY! Support {sup:.2f} / Recent {recent_sup:.2f} ke paas hai - Strong Entry"
            elif abs(entry - res)/entry < 0.003 or abs(entry - recent_res)/entry < 0.003:
                is_sr_entry = True
                sr_text = f"🔥 RESISTANCE PE ENTRY! Resistance {res:.2f} / Recent {recent_res:.2f} ke paas hai - Strong Entry"

            # Correct Entry Plan
            if side == "LONG":
                main = f"{'🔥 S/R ENTRY! ' if is_sr_entry else ''}🟢 LONG {display} @ {price:.2f}\nEntry {entry:.2f} | SL {sl:.2f} | TP1 {tp1:.2f} | TP2 {tp2:.2f}\n📊 Price Action: {pa_text}\n{sr_text}\n💰 Fund Used: {fund_used:.0f} Rs / {TOTAL_FUND:.0f} Rs | Lot/Qty: {qty:.4f} {display}\nRisk: {risk_amt:.0f} Rs | Profit TP1: +{risk_amt:.0f} Rs | Profit TP2: +{risk_amt*2:.0f} Rs | Loss SL: -{risk_amt:.0f} Rs\n📌 Plan: Entry pe lo, TP1 milte hi SL Entry pe trail ho jayega, fir TP2 tak hold karo"
            else:
                main = f"{'🔥 S/R ENTRY! ' if is_sr_entry else ''}🔴 SHORT {display} @ {price:.2f}\nEntry {entry:.2f} | SL {sl:.2f} | TP1 {tp1:.2f} | TP2 {tp2:.2f}\n📊 Price Action: {pa_text}\n{sr_text}\n💰 Fund Used: {fund_used:.0f} Rs / {TOTAL_FUND:.0f} Rs | Lot/Qty: {qty:.4f} {display}\nRisk: {risk_amt:.0f} Rs | Profit TP1: +{risk_amt:.0f} Rs | Profit TP2: +{risk_amt*2:.0f} Rs | Loss SL: -{risk_amt:.0f} Rs\n📌 Plan: Entry pe lo, TP1 milte hi SL Entry pe trail ho jayega, fir TP2 tak hold karo"
            # Fund State Update - Total Fund se ghatao
            fund_state["used"] += fund_used
            fund_state["balance"] = TOTAL_FUND - fund_state["used"] + total_profit - total_loss

        # Signal Alert
        sig2_o = float(r[-2][1]); sig2_c = float(r[-2][4]); sig2_h = float(r[-2][2]); sig2_l = float(r[-2][3])
        sig2_ema = ema_list[-2]
        is_signal = False; signal_text = ""
        if trigger_age_min <= 6:
            if sig2_c < sig2_ema and sig2_c > sig2_o:
                is_signal = True
                signal_text = f"⚠️ SIGNAL BANA HAI {display} - LONG ka chance\nSignal Candle 5 EMA ke neeche band @ {sig2_c:.2f}\nPrice Action: {price_action_analysis(sig2_o, sig2_c, sig2_h, sig2_l, sig_o, sig_c)}\nSupport: {sup:.2f} | Resistance: {res:.2f}\nAb Trigger ka wait karo: Agli candle {sig2_h:.2f} ke upar band hui to ENTRY banegi\nEntry hogi: {sig2_h:.2f} | SL: {sig2_l:.2f}"
            elif sig2_c > sig2_ema and sig2_c < sig2_o:
                is_signal = True
                signal_text = f"⚠️ SIGNAL BANA HAI {display} - SHORT ka chance\nSignal Candle 5 EMA ke upar band @ {sig2_c:.2f}\nPrice Action: {price_action_analysis(sig2_o, sig2_c, sig2_h, sig2_l, sig_o, sig_c)}\nSupport: {sup:.2f} | Resistance: {res:.2f}\nAb Trigger ka wait karo: Agli candle {sig2_l:.2f} ke neeche band hui to ENTRY banegi\nEntry hogi: {sig2_l:.2f} | SL: {sig2_h:.2f}"

        paper = f"Paper: Bal {balance:.0f} Rs / {TOTAL_FUND:.0f} Rs | Fund Used {fund_state['used']:.0f} Rs | Bacha {TOTAL_FUND - fund_state['used']:.0f} Rs | W {wins} L {losses} | Profit +{total_profit:.0f} Rs | Loss -{total_loss:.0f} Rs | Open: {open_trade if open_trade else 'Nahi'}"
        return {"text": main + "\n" + paper, "is_entry": is_entry, "is_signal": is_signal, "signal_text": signal_text, "display": display, "is_sr_entry": is_sr_entry}
    except Exception as e:
        return {"text": f"Error {display}: {e}", "is_entry": False, "is_signal": False, "signal_text": "", "display": display, "is_sr_entry": False}

try:
    tickers = get_json("/api/v3/ticker/24hr")
    banned = ["USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "USDPUSDT", "DAIUSDT", "EURUSDT", "WBTCUSDT", "PAXGUSDT", "BTCUSDT"]
    top5 = ["ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT"]
    if isinstance(tickers, list):
        usdt_pairs = []
        for t in tickers:
            if isinstance(t, dict) and "symbol" in t and "quoteVolume" in t and t["symbol"].endswith("USDT") and t["symbol"] not in banned:
                usdt_pairs.append(t)
        usdt_pairs = sorted(usdt_pairs, key=lambda x: float(x.get("quoteVolume", 0)), reverse=True)
        if len(usdt_pairs) >= 5:
            top5 = [t["symbol"] for t in usdt_pairs[:5]]

    fund_state = {"balance": TOTAL_FUND, "used": 0}
    results = []
    results.append(check_coin("BTCUSDT", "BTC", fund_state))
    results.append(check_coin("PAXGUSDT", "GOLD (PAXG)", fund_state))
    for c in top5:
        res = check_coin(c, c.replace("USDT", ""), fund_state)
        if res:
            results.append(res)
    results = [r for r in results if r is not None]
    entries = [r for r in results if r["is_entry"]]
    sr_entries = [r for r in entries if r.get("is_sr_entry")]
    signals = [r for r in results if r.get("is_signal") and not r["is_entry"]]
    now_utc = datetime.datetime.utcnow()
    now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    is_hourly = now_ist.minute < 10

    if sr_entries:
        # S/R wali Entry sabse pehle, Special Alert
        msg = "🔥🔥 SPECIAL ALERT - SUPPORT / RESISTANCE PE ENTRY BANI! 🔥🔥\n\n" + "\n\n".join([r["text"] for r in sr_entries])
        print(msg); send(msg)
        # Baaki normal Entry bhi hai to alag se bhejo
        other = [r for r in entries if not r.get("is_sr_entry")]
        if other:
            msg2 = "🚨 ENTRY BANI!\n\n" + "\n\n".join([r["text"] for r in other])
            send(msg2)
    elif entries:
        msg = "🚨 ENTRY BANI!\n\n" + "\n\n".join([r["text"] for r in entries])
        print(msg); send(msg)
    elif signals:
        msg = "⚠️ SIGNAL ALERT - Pehle se taiyaar raho!\n\n" + "\n\n".join([r["signal_text"] for r in signals])
        print(msg); send(msg)
    elif is_hourly:
        msg = f"🕐 1 GHANTE KA UPDATE - {now_ist.strftime('%I:%M %p')} IST\nKoi Entry Nahi Bani\nFund: {TOTAL_FUND:.0f} Rs | Used: {fund_state['used']:.0f} Rs | Bacha: {TOTAL_FUND - fund_state['used']:.0f} Rs\n\n" + "\n\n".join([r["text"] for r in results])
        print(msg); send(msg)
    else:
        print("No Entry - Telegram nahi bheja")
        for r in results:
            print(r["text"])
except Exception as e:
    print("Error:", e)
    send(f"Bot Error: {e}")
