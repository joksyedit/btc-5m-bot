import requests, os, datetime

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        r = requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
        print("Telegram Sent - Status:", r.status_code)
    except Exception as e:
        print("Telegram Error:", e)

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
        # Bybit - Binance jaisa hi, par USA se block nahi hota
        url = f"https://api.bybit.com/v5/market/kline?category=spot&symbol={symbol}&interval=5&limit=50"
        r = requests.get(url, timeout=15).json()
        # Bybit ka data ulta aata hai, isliye reverse karna hai
        klines = r.get("result", {}).get("list", [])
        if not klines or len(klines) < 10:
            print(f"No data {display}: {r}")
            return None
        klines = klines[::-1]  # Purana se Naya
        # Bybit format: [time, open, high, low, close, volume]
        closes = [float(x[4]) for x in klines]
        price = closes[-1]
        ema_list = get_ema(closes)

        balance = 1000.0
        wins = 0; losses = 0; open_trade = None
        i = 6
        while i < len(klines) - 1:
            sig_o = float(klines[i][1]); sig_c = float(klines[i][4]); sig_h = float(klines[i][2]); sig_l = float(klines[i][3])
            sig_ema = ema_list[i]
            trig_h = float(klines[i+1][2]); trig_l = float(klines[i+1][3])
            side = None; entry = 0; sl = 0; tp = 0
            if sig_c < sig_ema and sig_c > sig_o and trig_h > sig_h:
                side = "LONG"; entry = sig_h; sl = sig_l; tp = entry + (entry - sl)
            elif sig_c > sig_ema and sig_c < sig_o and trig_l < sig_l:
                side = "SHORT"; entry = sig_l; sl = sig_h; tp = entry - (sl - entry)
            if side:
                result = "OPEN"; pnl = 0
                for j in range(i+2, len(klines)):
                    h = float(klines[j][2]); l = float(klines[j][3])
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

        sig_o = float(klines[-3][1]); sig_c = float(klines[-3][4]); sig_h = float(klines[-3][2]); sig_l = float(klines[-3][3])
        sig_ema = ema_list[-3]
        trig_h = float(klines[-2][2]); trig_l = float(klines[-2][3])
        risk = abs(sig_h - sig_l)
        is_entry = False

        if sig_c < sig_ema and sig_c > sig_o and trig_h > sig_h:
            main = f"🟢 LONG {display} @ {price:.2f}\nEntry {sig_h:.2f} | SL {sig_l:.2f} | TP {sig_h + risk:.2f}"
            is_entry = True
        elif sig_c > sig_ema and sig_c < sig_o and trig_l < sig_l:
            main = f"🔴 SHORT {display} @ {price:.2f}\nEntry {sig_l:.2f} | SL {sig_h:.2f} | TP {sig_l - risk:.2f}"
            is_entry = True
        else:
            main = f"⏳ NO ENTRY {display} @ {price:.2f} | EMA {sig_ema:.2f}"

        paper = f"Paper: Bal {balance:.0f} | W {wins} L {losses} | Open: {open_trade if open_trade else 'Nahi'}"
        return {"text": main + "\n" + paper, "is_entry": is_entry, "display": display}
    except Exception as e:
        print(f"Error in check_coin {display}: {e}")
        return {"text": f"Error {display}: {e}", "is_entry": False, "display": display}

try:
    # Top 5 nikalna - Bybit se
    top5 = ["ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT"]
    try:
        t = requests.get("https://api.bybit.com/v5/market/tickers?category=spot", timeout=15).json()
        tickers = t.get("result", {}).get("list", [])
        banned = ["USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "USDPUSDT", "DAIUSDT", "EURUSDT", "WBTCUSDT", "PAXGUSDT", "BTCUSDT"]
        pairs = []
        for x in tickers:
            if not isinstance(x, dict):
                continue
            sym = x.get("symbol", "")
            if sym.endswith("USDT") and sym not in banned:
                try:
                    vol = float(x.get("turnover24h", 0))
                except:
                    vol = 0
                pairs.append((sym, vol))
        pairs = sorted(pairs, key=lambda y: y[1], reverse=True)
        if len(pairs) >= 5:
            top5 = [p[0] for p in pairs[:5]]
    except Exception as e:
        print(f"Top5 error, default use kar raha hu: {e}")

    results = []
    results.append(check_coin("BTCUSDT", "BTC"))
    results.append(check_coin("PAXGUSDT", "GOLD (PAXG)"))
    for c in top5:
        res = check_coin(c, c.replace("USDT", ""))
        if res:
            results.append(res)

    results = [r for r in results if r is not None]
    entries = [r for r in results if r["is_entry"]]
    now_utc = datetime.datetime.utcnow()
    now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    is_hourly = now_ist.minute < 10

    if entries:
        msg = "🚨 ENTRY BANI!\n\n" + "\n\n".join([r["text"] for r in entries])
        print(msg)
        send(msg)
    elif is_hourly:
        msg = f"🕐 1 GHANTE KA UPDATE - {now_ist.strftime('%I:%M %p')} IST\nKoi Entry Nahi Bani\n\n" + "\n\n".join([r["text"] for r in results])
        print(msg)
        send(msg)
    else:
        print("No Entry - Telegram nahi bheja, 1 ghante wale update ka wait kar raha hu.")
        for r in results:
            print(r["text"])

except Exception as e:
    print("Error:", e)
    send(f"Bot Error: {e}")
