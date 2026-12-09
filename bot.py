import requests, os, datetime, time

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
print("DEBUG TOKEN len:", len(TOKEN) if TOKEN else 0)
print("DEBUG CHAT len:", len(CHAT_ID) if CHAT_ID else 0)

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        r = requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
        print("Telegram Sent - Status:", r.status_code, "Body:", r.text[:200])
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
                print(f"Error from {base}: {data}")
                continue
            return data
        except Exception as e:
            print(f"Fetch fail {base}: {e}")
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

def check_coin(symbol, display):
    try:
        r = get_json(f"/api/v3/klines?symbol={symbol}&interval=5m&limit=50")
        if not isinstance(r, list) or len(r) < 10:
            return None
        closes = [float(x[4]) for x in r]
        price = closes[-1]
        ema_list = get_ema(closes)
        balance = 1000.0
        wins = 0; losses = 0; open_trade = None
        i = 6
        while i < len(r) - 1:
            sig_o = float(r[i][1]); sig_c = float(r[i][4]); sig_h = float(r[i][2]); sig_l = float(r[i][3])
            sig_ema = ema_list[i]
            trig_h = float(r[i+1][2]); trig_l = float(r[i+1][3])
            side = None; entry = 0; sl = 0; tp = 0
            if sig_c < sig_ema and sig_c > sig_o and trig_h > sig_h:
                side = "LONG"; entry = sig_h; sl = sig_l; tp = entry + (entry - sl)
            elif sig_c > sig_ema and sig_c < sig_o and trig_l < sig_l:
                side = "SHORT"; entry = sig_l; sl = sig_h; tp = entry - (sl - entry)
            if side:
                result = "OPEN"; pnl = 0
                for j in range(i+2, len(r)):
                    h = float(r[j][2]); l = float(r[j][3])
                    if side == "LONG":
                        if l <= sl: result = "SL"; pnl = -10; break
                        if h >= tp: result = "TP"; pnl = 10; break
                    else:
                        if h >= sl: result = "SL"; pnl = -10; break
                        if l <= tp: result = "TP"; pnl = 10; break
                if result == "TP": wins += 1; balance += pnl
                elif result == "SL": losses += 1; balance += pnl
                else: open_trade = f"{side} @ {entry:.2f} SL {sl:.2f} TP {tp:.2f}"
                i += 2
            else:
                i += 1

        # --- DUPLICATE FIX + SIGNAL ALERT YAHAN SE SHURU ---
        # Trigger candle kab band hui, uska time
        trigger_close_time = int(r[-2][0]) / 1000 + 300
        trigger_age_min = (time.time() - trigger_close_time) / 60

        sig_o = float(r[-3][1]); sig_c = float(r[-3][4]); sig_h = float(r[-3][2]); sig_l = float(r[-3][3])
        sig_ema = ema_list[-3]
        trig_h = float(r[-2][2]); trig_l = float(r[-2][3])
        risk = abs(sig_h - sig_l)
        is_entry = False

        if trigger_age_min > 6:
            # Purani Entry hai, dobara mat bhejo
            is_entry = False
            main = f"⏳ OLD ENTRY {display} @ {price:.2f} | Pehle bhej di hai, dobara nahi bhej raha"
        elif sig_c < sig_ema and sig_c > sig_o and trig_h > sig_h:
            main = f"🟢 LONG {display} @ {price:.2f}\nEntry {sig_h:.2f} | SL {sig_l:.2f} | TP {sig_h + risk:.2f}"
            is_entry = True
        elif sig_c > sig_ema and sig_c < sig_o and trig_l < sig_l:
            main = f"🔴 SHORT {display} @ {price:.2f}\nEntry {sig_l:.2f} | SL {sig_h:.2f} | TP {sig_l - risk:.2f}"
            is_entry = True
        else:
            main = f"⏳ NO ENTRY {display} @ {price:.2f} | EMA {sig_ema:.2f}"

        # --- SIGNAL ALERT - Entry se pehle wala ---
        # r[-2] = Abhi band hui candle, isko Signal maanenge
        sig2_o = float(r[-2][1]); sig2_c = float(r[-2][4]); sig2_h = float(r[-2][2]); sig2_l = float(r[-2][3])
        sig2_ema = ema_list[-2]
        is_signal = False
        signal_text = ""
        # Signal bhi sirf naya hona chahiye, purana Signal dobara mat bhejo
        if trigger_age_min <= 6:
            if sig2_c < sig2_ema and sig2_c > sig2_o:
                is_signal = True
                signal_text = f"⚠️ SIGNAL BANA HAI {display} - LONG ka chance\nSignal Candle band hui 5 EMA ke neeche @ {sig2_c:.2f}\nAb Trigger ka wait karo: Agli candle {sig2_h:.2f} ke upar band hui to ENTRY banegi\nEntry hogi: {sig2_h:.2f} | SL: {sig2_l:.2f}"
            elif sig2_c > sig2_ema and sig2_c < sig2_o:
                is_signal = True
                signal_text = f"⚠️ SIGNAL BANA HAI {display} - SHORT ka chance\nSignal Candle band hui 5 EMA ke upar @ {sig2_c:.2f}\nAb Trigger ka wait karo: Agli candle {sig2_l:.2f} ke neeche band hui to ENTRY banegi\nEntry hogi: {sig2_l:.2f} | SL: {sig2_h:.2f}"

        paper = f"Paper: Bal {balance:.0f} | W {wins} L {losses} | Open: {open_trade if open_trade else 'Nahi'}"
        return {"text": main + "\n" + paper, "is_entry": is_entry, "is_signal": is_signal, "signal_text": signal_text, "display": display}
    except Exception as e:
        return {"text": f"Error {display}: {e}", "is_entry": False, "is_signal": False, "signal_text": "", "display": display}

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
    results = []
    results.append(check_coin("BTCUSDT", "BTC"))
    results.append(check_coin("PAXGUSDT", "GOLD (PAXG)"))
    for c in top5:
        res = check_coin(c, c.replace("USDT", ""))
        if res:
            results.append(res)
    results = [r for r in results if r is not None]
    entries = [r for r in results if r["is_entry"]]
    signals = [r for r in results if r.get("is_signal") and not r["is_entry"]]
    now_utc = datetime.datetime.utcnow()
    now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    is_hourly = now_ist.minute < 10
    if entries:
        msg = "🚨 ENTRY BANI!\n\n" + "\n\n".join([r["text"] for r in entries])
        print(msg)
        send(msg)
    elif signals:
        # Entry nahi bani, par Signal ban gaya hai - Pehle se alert bhejo
        msg = "⚠️ SIGNAL ALERT - Pehle se taiyaar raho!\n\n" + "\n\n".join([r["signal_text"] for r in signals])
        print(msg)
        send(msg)
    elif is_hourly:
        msg = f"🕐 1 GHANTE KA UPDATE - {now_ist.strftime('%I:%M %p')} IST\nKoi Entry Nahi Bani\n\n" + "\n\n".join([r["text"] for r in results])
        print(msg)
        send(msg)
    else:
        print("No Entry - Telegram nahi bheja")
        for r in results:
            print(r["text"])
except Exception as e:
    print("Error:", e)
    send(f"Bot Error: {e}")
