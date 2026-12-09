import requests, os, datetime

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": CHAT_ID, "text": msg}, timeout=15)
        print("Telegram Sent")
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
        r = requests.get(f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=5m&limit=50", timeout=15).json()
        if not isinstance(r, list) or len(r) < 10:
            return None
        closes = [float(x[4]) for x in r]
        price = closes[-1]
        ema_list = get_ema(closes)

        # PAPER TRADING - Har coin pe alag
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

        sig_o = float(r[-3][1]); sig_c = float(r[-3][4]); sig_h = float(r[-3][2]); sig_l = float(r[-3][3])
        sig_ema = ema_list[-3]
        trig_h = float(r[-2][2]); trig_l = float(r[-2][3])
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
        return {"text": f"Error {display}: {e}", "is_entry": False, "display": display}

try:
    tickers = requests.get("https://api.binance.com/api/v3/ticker/24hr", timeout=15).json()
    banned = ["USDCUSDT", "FDUSDUSDT", "TUSDUSDT", "USDPUSDT", "DAIUSDT", "EURUSDT", "WBTCUSDT", "PAXGUSDT", "BTCUSDT"]
    usdt_pairs = [t for t in tickers if t["symbol"].endswith("USDT") and t["symbol"] not in banned]
    usdt_pairs = sorted(usdt_pairs, key=lambda x: float(x["quoteVolume"]), reverse=True)
    top5 = [t["symbol"] for t in usdt_pairs[:5]]

    results = []
    results.append(check_coin("BTCUSDT", "BTC"))
    results.append(check_coin("PAXGUSDT", "GOLD (PAXG)"))
    for c in top5:
        res = check_coin(c, c.replace("USDT", ""))
        if res:
            results.append(res)

    entries = [r for r in results if r["is_entry"]]
    # IST time nikalna - GitHub UTC me chalta hai, IST = UTC + 5:30
    now_utc = datetime.datetime.utcnow()
    now_ist = now_utc + datetime.timedelta(hours=5, minutes=30)
    is_hourly = now_ist.minute < 5  # Har ghante ke pehle 5 minute me hourly update

    if entries:
        # Entry bani to sirf Entry wala message bhejo
        msg = "🚨 ENTRY BANI!\n\n" + "\n\n".join([r["text"] for r in entries])
        print(msg)
        send(msg)
    elif is_hourly:
        # 1 ghante me koi entry nahi to 1 baar update bhejo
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
