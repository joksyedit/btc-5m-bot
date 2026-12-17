import os, json, logging, requests
from pathlib import Path
from datetime import datetime, timezone, timedelta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from news_engine import scan_and_analyze, get_news_bias

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state.json"
BASE_URL = "https://api.india.delta.exchange"
CAPITAL = 10000.0
RISK_PERCENT = 1.0
TP1_R = 1.2
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
NEWS_MAX_AGE_HOURS = 6
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("HumanBot")
SESSION = requests.Session()
SESSION.headers.update({"Accept": "application/json", "User-Agent": "HumanPaperBot/2.0"})

def N(x):
    try:
        return str(int(float(x)))
    except Exception:
        return "0"

def default_state():
    return {"capital": CAPITAL, "positions": {}, "last_processed": {}, "trades": [], "processed_news": [], "news_analysis": [], "version": 4, "nifty_open": {}, "nifty_done": [], "cool": {}, "nifty_report_sent_today": "", "crypto_report_sent_today": ""}

def load_state():
    if not STATE_FILE.exists():
        return default_state()
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return default_state()
    if not isinstance(data, dict):
        return default_state()
    d = default_state()
    for k, v in data.items():
        d[k] = v
    for k in ["positions", "last_processed", "trades", "processed_news", "news_analysis", "nifty_open", "nifty_done", "cool"]:
        if k not in d or not isinstance(d[k], (dict, list)):
            d[k] = default_state()[k]
    for k in list(d["positions"].keys()):
        v = d["positions"][k]
        if not isinstance(v, dict) or "entry" not in v or "sl" not in v:
            del d["positions"][k]
    return d

def save_state(state):
    tmp = STATE_FILE.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_FILE)

def telegram(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return False
    try:
        r = SESSION.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", json={"chat_id": TELEGRAM_CHAT_ID, "text": message}, timeout=20)
        return bool(r.json().get("ok"))
    except Exception:
        return False

def telegram_photo(path, caption):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return False
    try:
        with open(path, "rb") as f:
            r = SESSION.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendPhoto", data={"chat_id": TELEGRAM_CHAT_ID, "caption": caption}, files={"photo": f}, timeout=30)
        return bool(r.json().get("ok"))
    except Exception as e:
        log.warning("Photo fail %s", e)
        return False

def get_candles(symbol, resolution="5m", count=150):
    now = int(datetime.now(timezone.utc).timestamp())
    intervals = {"5m": 300, "1h": 3600, "4h": 14400}
    interval = intervals.get(resolution, 300)
    start = now - interval * (count + 5)
    r = SESSION.get(f"{BASE_URL}/v2/history/candles", params={"resolution": resolution, "symbol": symbol, "start": start, "end": now}, timeout=20)
    r.raise_for_status()
    payload = r.json()
    if not payload.get("success"):
        raise RuntimeError(f"Delta API error: {payload}")
    candles = []
    for row in payload.get("result", []):
        candles.append({"time": int(row["time"]), "open": float(row["open"]), "high": float(row["high"]), "low": float(row["low"]), "close": float(row["close"]), "volume": float(row.get("volume", 0))})
    candles.sort(key=lambda x: x["time"])
    current_bucket = now - (now % interval)
    candles = [c for c in candles if c["time"] + interval <= current_bucket]
    return candles[-count:]

def get_live_candles_delta(symbol, count=60):
    now = int(datetime.now(timezone.utc).timestamp())
    interval = 300
    start = now - interval * (count + 5)
    r = SESSION.get(f"{BASE_URL}/v2/history/candles", params={"resolution": "5m", "symbol": symbol, "start": start, "end": now}, timeout=20)
    r.raise_for_status()
    payload = r.json()
    candles = []
    for row in payload.get("result", []):
        candles.append({"time": int(row["time"]), "open": float(row["open"]), "high": float(row["high"]), "low": float(row["low"]), "close": float(row["close"]), "volume": float(row.get("volume", 0))})
    candles.sort(key=lambda x: x["time"])
    return candles[-count:]

def gj_yahoo(sym, interval, range_):
    try:
        url = "https://query1.finance.yahoo.com/v8/finance/chart/" + sym + "?range=" + range_ + "&interval=" + interval
        r = SESSION.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        d = r.json()
        res = d["chart"]["result"][0]
        ts = res["timestamp"]
        q = res["indicators"]["quote"][0]
        out = []
        for i in range(len(ts)):
            if q["close"][i] is None:
                continue
            out.append({"time": int(ts[i]), "open": float(q["open"][i]), "high": float(q["high"][i]), "low": float(q["low"][i]), "close": float(q["close"][i]), "volume": float(q["volume"][i] or 0)})
        return out
    except Exception:
        return []

def get_nifty_live_premium(strike, opt_type):
    try:
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0", "Accept": "application/json", "Accept-Language": "en-US,en;q=0.9"})
        s.get("https://www.nseindia.com", timeout=10)
        r = s.get("https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY", timeout=15)
        d = r.json()
        for row in d["records"]["data"]:
            if row.get("strikePrice") == strike:
                side = row.get(opt_type)
                if side:
                    return float(side["lastPrice"]), float(side.get("impliedVolatility", 0)), int(side.get("openInterest", 0))
        return None, 0, 0
    except Exception as e:
        log.warning("NIFTY Premium Error %s", e)
        return None, 0, 0

def calc_ema(values, period=5):
    if len(values) < period:
        return []
    mult = 2 / (period + 1)
    res = [sum(values[:period]) / period]
    for price in values[period:]:
        res.append((price - res[-1]) * mult + res[-1])
    return res

def draw_chart(candles, entry, sl, tp1, title, path):
    data = candles[-48:]
    if len(data) < 10:
        return False
    try:
        fig, ax = plt.subplots(figsize=(10, 5))
        for i, c in enumerate(data):
            color = "green" if c["close"] >= c["open"] else "red"
            ax.plot([i, i], [c["low"], c["high"]], color=color, linewidth=1)
            ax.plot([i, i], [c["open"], c["close"]], color=color, linewidth=3)
        closes = [c["close"] for c in data]
        ema = calc_ema(closes, 5)
        if ema:
            offset = len(closes) - len(ema)
            ax.plot(range(offset, len(closes)), ema, color="blue", linewidth=1, label="EMA5")
        ax.axhline(entry, color="green", linestyle="--", linewidth=1, label=f"Entry {entry:.2f}")
        ax.axhline(sl, color="red", linestyle="--", linewidth=1, label=f"SL {sl:.2f}")
        ax.axhline(tp1, color="blue", linestyle="--", linewidth=1, label=f"TP1 {tp1:.2f}")
        ax.set_title(title)
        ax.legend(fontsize=7)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=120)
        plt.close(fig)
        return True
    except Exception as e:
        log.warning("Chart fail %s", e)
        return False

def candle_name(c):
    body = abs(c["close"] - c["open"])
    rng = c["high"] - c["low"]
    if rng <= 0:
        return "Doji"
    if body / rng < 0.2:
        return "Doji"
    if body / rng > 0.6:
        return "Strong Green" if c["close"] > c["open"] else "Strong Red"
    upper = c["high"] - max(c["open"], c["close"])
    lower = min(c["open"], c["close"]) - c["low"]
    if lower > body * 2 and upper < body:
        return "Hammer"
    if upper > body * 2 and lower < body:
        return "Shooting Star"
    return "Normal"

def pattern_name(candles):
    if len(candles) < 10:
        return "No Pattern"
    last = candles[-1]
    prev = candles[-2]
    if last["close"] > prev["open"] and last["open"] < prev["close"] and prev["close"] < prev["open"] and last["close"] > last["open"]:
        return "Bullish Engulfing"
    if last["close"] < prev["open"] and last["open"] > prev["close"] and prev["close"] > prev["open"] and last["close"] < last["open"]:
        return "Bearish Engulfing"
    highs = [c["high"] for c in candles[-20:]]
    lows = [c["low"] for c in candles[-20:]]
    if max(highs) - min(lows) == 0:
        return "No Pattern"
    if highs[-1] > max(highs[:-1]) * 0.999 and lows[-1] > min(lows):
        return "Breakout Up"
    if lows[-1] < min(lows[:-1]) * 1.001 and highs[-1] < max(highs):
        return "Breakdown Down"
    return "Range / Flag"

def analyze_4h(candles):
    if len(candles) < 20:
        return {"trend": "NEUTRAL", "support": 0, "resistance": 0, "candle": "-", "pattern": "-"}
    closes = [c["close"] for c in candles]
    ema = calc_ema(closes, 20)
    trend = "NEUTRAL"
    if ema:
        if closes[-1] > ema[-1]:
            trend = "UP"
        elif closes[-1] < ema[-1]:
            trend = "DOWN"
    support = min(c["low"] for c in candles[-20:])
    resistance = max(c["high"] for c in candles[-20:])
    return {"trend": trend, "support": support, "resistance": resistance, "candle": candle_name(candles[-1]), "pattern": pattern_name(candles)}

def side_from_ema(candles):
    if len(candles) < 10:
        return None
    closes = [c["close"] for c in candles]
    ema = calc_ema(closes, 5)
    if not ema:
        return None
    if closes[-1] > ema[-1] and closes[-2] <= ema[-2] if len(ema) > 1 else False:
        return "LONG"
    if closes[-1] < ema[-1] and closes[-2] >= ema[-2] if len(ema) > 1 else False:
        return "SHORT"
    # Agar abhi cross nahi, par price EMA ke upar / neeche hai to bhi side batao
    if closes[-1] > ema[-1]:
        return "LONG"
    if closes[-1] < ema[-1]:
        return "SHORT"
    return None

def decide_entry_type(live_candle, news_ok):
    body = abs(live_candle["close"] - live_candle["open"])
    total = live_candle["high"] - live_candle["low"]
    strong = False
    if total > 0 and body / total > 0.6:
        strong = True
    if strong and news_ok:
        return "INSTANT"
    return "CLOSE_WAIT"

def recent_news(state):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=NEWS_MAX_AGE_HOURS)
    valid = []
    for item in state.get("news_analysis", []):
        try:
            at = datetime.fromisoformat(item["analyzed_at"].replace("Z", "+00:00"))
            if at < cutoff:
                continue
            valid.append(item)
        except Exception:
            continue
    return valid

def hybrid_news_bias(state, asset):
    return get_news_bias(recent_news(state), asset)

def calc_qty(capital, entry, sl):
    risk_amt = capital * RISK_PERCENT / 100
    risk_unit = abs(entry - sl)
    if risk_unit <= 0:
        return 0.0
    qty = risk_amt / risk_unit
    max_q = capital / entry if entry > 0 else 0
    return max(0.0, min(qty, max_q))

def nifty_trade(state):
    try:
        now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
        hr, mi = now.hour, now.minute
        is_open = bool(state.get("nifty_open"))
        if not is_open:
            if hr < 9 or (hr == 9 and mi < 15) or hr > 15 or (hr == 15 and mi >= 30):
                return
        candles_5m = gj_yahoo("^NSEI", "5m", "5d")
        candles_1h = gj_yahoo("^NSEI", "60m", "1mo")
        candles_4h = gj_yahoo("^NSEI", "60m", "3mo")
        if len(candles_5m) < 50 or len(candles_1h) < 10:
            return
        a4 = analyze_4h(candles_4h)
        closes_5 = [c["close"] for c in candles_5m]
        ema_5 = calc_ema(closes_5, 5)
        if not ema_5:
            return
        ema_val = ema_5[-1]
        live = candles_5m[-1]
        prev = candles_5m[-2]
        p5 = live["close"]
        if is_open:
            t = state["nifty_open"]
            side = t.get("side", "LONG")
            en = t.get("en", p5)
            prem = t.get("prem", 100)
            strike = t.get("strike", int(round(en / 50) * 50))
            cur_live, _, _ = get_nifty_live_premium(strike, "CE" if side == "LONG" else "PE")
            cur_prem = cur_live if (cur_live is not None and cur_live > 0) else prem
            if cur_prem <= t.get("sl_prem", prem - 25):
                pnl = (cur_prem - prem) * 75
                state["nifty_done"].append({"c": "NIFTY", "s": side, "p": pnl, "r": "Premium SL kata", "en": en, "ex": p5, "opt": t.get("opt", "")})
                state["nifty_open"] = {}
                save_state(state)
                telegram(f"TRADE CLOSE NIFTY {t.get('opt','')}\nEntry Premium LIVE {N(prem)} Exit Premium LIVE {N(cur_prem)}\nNifty Exit {N(p5)}\nP&L {N(pnl)}")
                return
            if t.get("trail", 0) == 0 and cur_prem >= t.get("tp1_prem", prem + 30):
                t["trail"] = 1
                t["sl_prem"] = prem
                state["nifty_open"] = t
                save_state(state)
                telegram(f"TP1 HIT NIFTY {t.get('opt','')}\nPremium LIVE {N(cur_prem)}\nSL ab Entry Premium {N(prem)} pe. Risk Free")
                return
            if hr == 15 and mi >= 30:
                pnl = (cur_prem - prem) * 75
                state["nifty_done"].append({"c": "NIFTY", "s": side, "p": pnl, "r": "Market band", "en": en, "ex": p5, "opt": t.get("opt", "")})
                state["nifty_open"] = {}
                save_state(state)
                telegram(f"TRADE CLOSE NIFTY {t.get('opt','')} - MARKET BAND\nExit Premium LIVE {N(cur_prem)}\nP&L {N(pnl)}")
                return
            return
        # Naya Entry - 1H + 5M dono ek side hone chahiye
        news = hybrid_news_bias(state, "BTC")
        news_ok = True
        if news and news.get("bias") in ("bullish", "bearish"):
            news_ok = True
        side_1h = side_from_ema(candles_1h)
        side_5m = None
        if p5 > ema_val and prev["close"] <= ema_val:
            side_5m = "LONG"
        if p5 < ema_val and prev["close"] >= ema_val:
            side_5m = "SHORT"
        if side_5m is None:
            return
        if side_1h != side_5m:
            return
        side = side_5m
        if news:
            exp = "bullish" if side == "LONG" else "bearish"
            if news["bias"] != exp:
                return
        entry_type = decide_entry_type(live, news_ok)
        if entry_type == "CLOSE_WAIT":
            if side == "LONG" and not (prev["close"] > ema_val):
                return
            if side == "SHORT" and not (prev["close"] < ema_val):
                return
        if side == "LONG":
            sl = prev["low"]
            if sl >= p5:
                sl = p5 * 0.998
        else:
            sl = prev["high"]
            if sl <= p5:
                sl = p5 * 1.002
        risk = abs(p5 - sl)
        if risk < p5 * 0.001:
            risk = p5 * 0.001
            sl = p5 - risk if side == "LONG" else p5 + risk
        strike = int(round(p5 / 50) * 50)
        opt = str(strike) + " CE" if side == "LONG" else str(strike) + " PE"
        prem_live, iv_live, oi_live = get_nifty_live_premium(strike, "CE" if side == "LONG" else "PE")
        if prem_live is None or prem_live <= 0:
            log.info("NIFTY Live Premium nahi mila, Entry nahi li")
            return
        prem = prem_live
        sl_prem = prem - risk * 0.5
        if sl_prem < 5:
            sl_prem = 5
        tp1_prem = prem + risk * 0.5
        tp1 = p5 + risk if side == "LONG" else p5 - risk
        fu = prem * 75
        state["nifty_open"] = {"side": side, "en": p5, "sl": sl, "tp1": tp1, "trail": 0, "fund": fu, "opt": opt, "prem": prem, "tp1_prem": tp1_prem, "strike": strike, "sl_prem": sl_prem, "iv": iv_live, "oi": oi_live, "entry_type": entry_type}
        save_state(state)
        chart_path = str(ROOT / "chart_nifty.png")
        ok_chart = draw_chart(candles_5m, p5, sl, tp1, f"NIFTY 5m - {side} - Entry {p5:.2f}", chart_path)
        cap = f"ENTRY NIFTY OPTION {side} - {entry_type}\nOPTION: {opt} BUY\nNifty Spot LIVE {N(p5)} Strike {N(strike)}\nPremium LIVE {N(prem)} IV {N(iv_live)}% OI {N(oi_live)}\nSL Premium {N(sl_prem)} TP1 Premium {N(tp1_prem)}\nSL Nifty {N(sl)} TP1 Nifty {N(tp1)}\n1H: {side_1h} 5M: {side_5m}\n4H: Trend {a4['trend']} Support {N(a4['support'])} Resistance {N(a4['resistance'])} Candle {a4['candle']} Pattern {a4['pattern']}\nNews: {'Badi News - ' + news.get('title','') if news else 'Koi Badi News Nahi'}"
        if ok_chart:
            telegram_photo(chart_path, cap)
        else:
            telegram(cap)
    except Exception as e:
        log.exception("Nifty Error %s", e)

def process_market(state, market, symbol):
    try:
        candles_closed = get_candles(symbol, "5m", 150)
        if len(candles_closed) < 50:
            return
        candles_live = get_live_candles_delta(symbol, 60)
        if len(candles_live) < 50:
            candles_live = candles_closed
        if market in state["positions"]:
            pos = state["positions"][market]
            latest = candles_closed[-1]
            side = pos["side"]
            sl = pos["sl"]
            entry = pos["entry"]
            tp1 = pos["tp1"]
            if side == "LONG":
                if latest["low"] <= sl:
                    reason = "TRAIL SL HIT - PROFIT BOOK" if pos.get("tp1_hit") else "STOP LOSS HIT"
                    close_position(state, market, sl, reason, candles_live)
                    return
                if not pos.get("tp1_hit") and latest["high"] >= tp1:
                    pos["tp1_hit"] = True
                    pos["sl"] = entry
                    telegram(f"TP1 HIT: {market}\nSL moved to breakeven.")
                if pos.get("tp1_hit"):
                    new_sl = latest["low"]
                    if new_sl > pos["sl"] and new_sl < latest["close"]:
                        pos["sl"] = new_sl
            else:
                if latest["high"] >= sl:
                    reason = "TRAIL SL HIT - PROFIT BOOK" if pos.get("tp1_hit") else "STOP LOSS HIT"
                    close_position(state, market, sl, reason, candles_live)
                    return
                if not pos.get("tp1_hit") and latest["low"] <= tp1:
                    pos["tp1_hit"] = True
                    pos["sl"] = entry
                    telegram(f"TP1 HIT: {market}\nSL moved to breakeven.")
                if pos.get("tp1_hit"):
                    new_sl = latest["high"]
                    if new_sl < pos["sl"] and new_sl > latest["close"]:
                        pos["sl"] = new_sl
            return
        candle_id = str(candles_closed[-1]["time"])
        if state["last_processed"].get(market) == candle_id:
            return
        state["last_processed"][market] = candle_id
        closes = [c["close"] for c in candles_closed]
        ema_list = calc_ema(closes, 5)
        if not ema_list:
            return
        ema_val = ema_list[-1]
        live = candles_live[-1]
        prev = candles_closed[-1]
        p5 = live["close"]
        # 1H + 5M alignment
        candles_1h = get_candles(symbol, "1h", 100)
        candles_4h = get_candles(symbol, "4h", 100)
        a4 = analyze_4h(candles_4h)
        side_1h = side_from_ema(candles_1h)
        side_5m = None
        if p5 > ema_val and prev["close"] <= ema_val:
            side_5m = "LONG"
        if p5 < ema_val and prev["close"] >= ema_val:
            side_5m = "SHORT"
        if side_5m is None:
            return
        if side_1h != side_5m:
            return
        side = side_5m
        news = hybrid_news_bias(state, market)
        if news:
            exp = "bullish" if side == "LONG" else "bearish"
           if news["bias"] != exp:
                return
        entry_type = decide_entry_type(live, True)
        if entry_type == "CLOSE_WAIT":
            if side == "LONG" and not (prev["close"] > ema_val):
                return
            if side == "SHORT" and not (prev["close"] < ema_val):
                return
        if side == "LONG":
            sl = prev["low"]
            if sl >= p5:
                sl = p5 * 0.998
        else:
            sl = prev["high"]
            if sl <= p5:
                sl = p5 * 1.002
        risk = abs(p5 - sl)
        if risk <= 0:
            return
        tp1 = p5 + risk * TP1_R if side == "LONG" else p5 - risk * TP1_R
        qty = calc_qty(state["capital"], p5, sl)
        if qty <= 0:
            return
        state["positions"][market] = {"side": side, "entry": p5, "sl": sl, "initial_sl": sl, "tp1": tp1, "quantity": qty, "risk": risk, "tp1_hit": False, "opened_at": live["time"], "news_title": news.get("title", "") if news else "", "news_bias": news.get("bias", "") if news else "", "entry_type": entry_type}
        save_state(state)
        chart_path = str(ROOT / f"chart_{market}.png")
        ok_chart = draw_chart(candles_live, p5, sl, tp1, f"{market} 5m - {side} - Entry {p5:.2f}", chart_path)
        cap = f"ENTRY {market} {side} - {entry_type}\nEn {p5:.2f} SL {sl:.2f} TP1 {tp1:.2f}\nQty {qty:.6f} EMA5 {ema_val:.2f}\n1H: {side_1h} 5M: {side_5m}\n4H: Trend {a4['trend']} Support {a4['support']:.2f} Resistance {a4['resistance']:.2f} Candle {a4['candle']} Pattern {a4['pattern']}\nNews: {'Badi News - ' + news.get('title','') if news else 'Koi Badi News Nahi'}"
        if ok_chart:
            telegram_photo(chart_path, cap)
        else:
            telegram(cap)
    except Exception as e:
        log.exception("Market error %s %s", market, e)

def close_position(state, market, exit_price, reason, candles_live=None):
    pos = state["positions"].get(market)
    if not pos:
        return
    entry = pos["entry"]
    qty = pos["quantity"]
    pnl = (exit_price - entry) * qty if pos["side"] == "LONG" else (entry - exit_price) * qty
    state["capital"] += pnl
    state["trades"].append({"market": market, "side": pos["side"], "entry": entry, "exit": exit_price, "quantity": qty, "pnl": pnl, "reason": reason, "closed_at": datetime.now(timezone.utc).isoformat()})
    del state["positions"][market]
    telegram(f"TRADE CLOSED {market}\nReason: {reason}\nEntry: {entry:.2f}\nExit: {exit_price:.2f}\nP&L: {pnl:.2f}\nCapital: {state['capital']:.2f}")

def main():
    if os.getenv("TRADING_MODE", "PAPER").upper() != "PAPER":
        raise RuntimeError("PAPER mode only")
    state = load_state()
    try:
        decisions = scan_and_analyze(state)
        for item in decisions:
            analysis = item.get("analysis", {})
            if not analysis.get("relevant"):
                continue
            if analysis.get("importance") != "high":
                continue
            # Sirf Badi News Telegram pe - Confidence 80+ wali hi
            btc_conf = analysis.get("btc", {}).get("confidence", 0)
            gold_conf = analysis.get("gold", {}).get("confidence", 0)
            if max(btc_conf, gold_conf) < 80:
                continue
            telegram(f"HIGH IMPACT NEWS\n\n{item.get('title','')}\n\n{analysis.get('summary','')}\n\nBTC: {analysis.get('btc',{}).get('bias')} GOLD: {analysis.get('gold',{}).get('bias')}\nSource: {item.get('url','')}")
        save_state(state)
    except Exception:
        log.exception("News engine failed")
    nifty_trade(state)
    save_state(state)
    for market, symbol in {"BTC": "BTCUSD", "GOLD": "GOLDUSD"}.items():
        try:
            process_market(state, market, symbol)
            save_state(state)
        except Exception as e:
            log.exception("Market error %s %s", market, e)
    save_state(state)
    now_ist = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    today = now_ist.strftime("%Y-%m-%d")
    if now_ist.hour == 15 and 30 <= now_ist.minute < 35:
        if state.get("nifty_report_sent_today") != today:
            done = state.get("nifty_done", [])
            wins = sum(1 for x in done if x["p"] > 0)
            tot = len(done)
            net = sum(x["p"] for x in done)
            if tot == 0:
                telegram(f"NIFTY DAILY REPORT - 3:30 PM\nAaj NIFTY me koi Trade nahi bana\nTotal 0 Win 0 Net P&L 0\nKal 9:15 se fir se Entry dekhega")
            else:
                telegram(f"NIFTY DAILY REPORT - 3:30 PM\nTotal {tot} Win {wins} Net P&L {N(net)}")
            state["nifty_done"] = []
            state["nifty_report_sent_today"] = today
            save_state(state)
    if now_ist.hour == 23 and now_ist.minute < 10:
        if state.get("crypto_report_sent_today") != today:
            trades = state.get("trades", [])
            wins = sum(1 for x in trades if x["pnl"] > 0)
            tot = len(trades)
            net = sum(x["pnl"] for x in trades)
            if tot == 0:
                telegram(f"DAILY REPORT - PAPER TRADE\nAaj BTC / GOLD me koi Trade nahi bana\nTotal 0 Win 0 Net P&L 0\nCapital {state['capital']:.2f}")
            else:
                telegram(f"DAILY REPORT - PAPER TRADE\nTotal {tot} Win {wins} Net P&L {net:.2f}\nCapital {state['capital']:.2f}")
            state["trades"] = []
            state["crypto_report_sent_today"] = today
            save_state(state)

if __name__ == "__main__":
    main()
