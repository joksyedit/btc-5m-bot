import os, json, logging, requests
from pathlib import Path
from datetime import datetime, timezone, timedelta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from news_engine import scan_and_analyze, get_news_bias
ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state.json"
BASE = "https://api.india.delta.exchange"
CAP = 10000.0
TOK = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT = os.getenv("TELEGRAM_CHAT_ID", "")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("Bot")
S = requests.Session()
S.headers.update({"User-Agent": "HumanPaperBot/2.0"})
def N(x):
    try:
        return str(int(float(x)))
    except Exception:
        return "0"
def DS():
    return {"capital": CAP, "pos": {}, "lp": {}, "tr": [], "pn": [], "na": [], "no": {}, "nd": [], "nr": "", "cr": ""}
def LS():
    if not STATE_FILE.exists():
        return DS()
    try:
        d = json.load(open(STATE_FILE))
        o = DS()
        o.update(d)
        return o
    except Exception:
        return DS()
def SV(st):
    open(STATE_FILE, "w").write(json.dumps(st, indent=2))
def TG(m):
    try:
        return S.post(f"https://api.telegram.org/bot{TOK}/sendMessage", json={"chat_id": CHAT, "text": m}, timeout=20).json().get("ok")
    except Exception:
        return False
def TP(p, c):
    try:
        with open(p, "rb") as f:
            return S.post(f"https://api.telegram.org/bot{TOK}/sendPhoto", data={"chat_id": CHAT, "caption": c}, files={"photo": f}, timeout=30).json().get("ok")
    except Exception:
        return False
def EMA(v, n=5):
    if len(v) < n:
        return []
    m = 2 / (n + 1)
    r = [sum(v[:n]) / n]
    for x in v[n:]:
        r.append((x - r[-1]) * m + r[-1])
    return r
def GC(sym, res="5m", cnt=150):
    now = int(datetime.now(timezone.utc).timestamp())
    iv = {"5m": 300, "1h": 3600, "4h": 14400}[res]
    st = now - iv * (cnt + 5)
    d = S.get(f"{BASE}/v2/history/candles", params={"resolution": res, "symbol": sym, "start": st, "end": now}, timeout=20).json()
    cs = [{"time": int(x["time"]), "open": float(x["open"]), "high": float(x["high"]), "low": float(x["low"]), "close": float(x["close"]), "volume": float(x.get("volume", 0))} for x in d.get("result", [])]
    cs.sort(key=lambda x: x["time"])
    cb = now - (now % iv)
    return [c for c in cs if c["time"] + iv <= cb][-cnt:]
def YH(sym, interval, rng):
    try:
        d = S.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval={interval}", headers={"User-Agent": "Mozilla/5.0"}, timeout=15).json()
        r = d["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        return [{"time": int(r["timestamp"][i]), "open": float(q["open"][i]), "high": float(q["high"][i]), "low": float(q["low"][i]), "close": float(q["close"][i]), "volume": float(q["volume"][i] or 0)} for i in range(len(r["timestamp"])) if q["close"][i] is not None]
    except Exception:
        return []
def PREM(strike, typ):
    try:
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0"})
        s.get("https://www.nseindia.com", timeout=10)
        d = s.get("https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY", timeout=15).json()
        for row in d["records"]["data"]:
            if row.get("strikePrice") == strike and row.get(typ):
                return float(row[typ]["lastPrice"]), float(row[typ].get("impliedVolatility", 0)), int(row[typ].get("openInterest", 0))
        return None, 0, 0
    except Exception:
        return None, 0, 0
def CHART(cs, en, sl, tp, title, path):
    data = cs[-48:]
    if len(data) < 10:
        return False
    try:
        fig, ax = plt.subplots(figsize=(10, 5))
        for i, c in enumerate(data):
            col = "green" if c["close"] >= c["open"] else "red"
            ax.plot([i, i], [c["low"], c["high"]], color=col, linewidth=1)
            ax.plot([i, i], [c["open"], c["close"]], color=col, linewidth=3)
        em = EMA([c["close"] for c in data], 5)
        if em:
            ax.plot(range(len(data) - len(em), len(data)), em, color="blue", linewidth=1, label="EMA5")
        ax.axhline(en, color="green", linestyle="--", label=f"Entry {en:.2f}")
        ax.axhline(sl, color="red", linestyle="--", label=f"SL {sl:.2f}")
        ax.axhline(tp, color="blue", linestyle="--", label=f"TP1 {tp:.2f}")
        ax.set_title(title)
        ax.legend(fontsize=7)
        ax.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig(path, dpi=120)
        plt.close(fig)
        return True
    except Exception:
        return False
def A4(cs):
    if len(cs) < 20:
        return "NEUTRAL", 0, 0, "-", "-"
    cl = [c["close"] for c in cs]
    em = EMA(cl, 20)
    tr = "UP" if em and cl[-1] > em[-1] else ("DOWN" if em and cl[-1] < em[-1] else "NEUTRAL")
    sup = min(c["low"] for c in cs[-20:])
    res = max(c["high"] for c in cs[-20:])
    last = cs[-1]
    body = abs(last["close"] - last["open"])
    rng = last["high"] - last["low"]
    cn = "Doji" if rng <= 0 or body / rng < 0.2 else ("Strong Green" if body / rng > 0.6 and last["close"] > last["open"] else ("Strong Red" if body / rng > 0.6 else "Normal"))
    return tr, sup, res, cn, "Range"
def SIDE(cs):
    if len(cs) < 10:
        return None
    em = EMA([c["close"] for c in cs], 5)
    if not em:
        return None
    return "LONG" if cs[-1]["close"] > em[-1] else ("SHORT" if cs[-1]["close"] < em[-1] else None)
def NB(st, asset):
    cut = datetime.now(timezone.utc) - timedelta(hours=6)
    v = []
    for it in st.get("na", []):
        try:
            if datetime.fromisoformat(it["analyzed_at"].replace("Z", "+00:00")) >= cut:
                v.append(it)
        except Exception:
            pass
    return get_news_bias(v, asset)
    def NFT(st):
    try:
        now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
        hr, mi = now.hour, now.minute
        is_open = bool(st.get("no"))
        if not is_open:
            if hr < 9 or (hr == 9 and mi < 15) or hr > 15 or (hr == 15 and mi >= 30):
                return
        c5 = YH("^NSEI", "5m", "5d")
        c1 = YH("^NSEI", "60m", "1mo")
        c4 = YH("^NSEI", "60m", "3mo")
        if len(c5) < 50 or len(c1) < 10:
            return
        tr4, sup, res, cn, pat = A4(c4)
        em5 = EMA([c["close"] for c in c5], 5)
        if not em5:
            return
        emv = em5[-1]
        live = c5[-1]
        prev = c5[-2]
        p5 = live["close"]
        if is_open:
            t = st["no"]
            side = t.get("side", "LONG")
            prem = t.get("prem", 100)
            strike = t.get("strike", int(round(t.get("en", p5) / 50) * 50))
            cur, _, _ = PREM(strike, "CE" if side == "LONG" else "PE")
            cur = cur if cur is not None and cur > 0 else prem
            if cur <= t.get("sl_prem", prem - 25):
                pnl = (cur - prem) * 75
                st["nd"].append({"p": pnl})
                st["no"] = {}
                SV(st)
                TG(f"TRADE CLOSE NIFTY {t.get('opt','')}\nEntry Premium LIVE {N(prem)} Exit Premium LIVE {N(cur)}\nP&L {N(pnl)}")
                return
            if t.get("trail", 0) == 0 and cur >= t.get("tp1_prem", prem + 30):
                t["trail"] = 1
                t["sl_prem"] = prem
                st["no"] = t
                SV(st)
                TG(f"TP1 HIT NIFTY {t.get('opt','')}\nPremium LIVE {N(cur)}\nSL ab Entry Premium {N(prem)} pe. Risk Free")
                return
            if hr == 15 and mi >= 30:
                pnl = (cur - prem) * 75
                st["nd"].append({"p": pnl})
                st["no"] = {}
                SV(st)
                TG(f"TRADE CLOSE NIFTY {t.get('opt','')} - MARKET BAND\nExit Premium LIVE {N(cur)}\nP&L {N(pnl)}")
                return
            return
        news = NB(st, "BTC")
        s1 = SIDE(c1)
        s5 = None
        if p5 > emv and prev["close"] <= emv:
            s5 = "LONG"
        if p5 < emv and prev["close"] >= emv:
            s5 = "SHORT"
        if s5 is None or s1 != s5:
            return
        side = s5
        if news:
            exp = "bullish" if side == "LONG" else "bearish"
            if news["bias"] != exp:
                return
        et = "INSTANT" if live["high"] > live["low"] and abs(live["close"] - live["open"]) / (live["high"] - live["low"]) > 0.6 else "CLOSE_WAIT"
        if et == "CLOSE_WAIT":
            if side == "LONG" and not (prev["close"] > emv):
                return
            if side == "SHORT" and not (prev["close"] < emv):
                return
        sl = prev["low"] if side == "LONG" else prev["high"]
        if side == "LONG" and sl >= p5:
            sl = p5 * 0.998
        if side == "SHORT" and sl <= p5:
            sl = p5 * 1.002
        risk = abs(p5 - sl)
        if risk < p5 * 0.001:
            risk = p5 * 0.001
            sl = p5 - risk if side == "LONG" else p5 + risk
        strike = int(round(p5 / 50) * 50)
        opt = str(strike) + " CE" if side == "LONG" else str(strike) + " PE"
        prem, iv, oi = PREM(strike, "CE" if side == "LONG" else "PE")
        if prem is None or prem <= 0:
            return
        slp = max(5, prem - risk * 0.5)
        tpp = prem + risk * 0.5
        tp1 = p5 + risk if side == "LONG" else p5 - risk
        st["no"] = {"side": side, "en": p5, "sl": sl, "tp1": tp1, "trail": 0, "opt": opt, "prem": prem, "tp1_prem": tpp, "strike": strike, "sl_prem": slp, "iv": iv, "oi": oi, "entry_type": et}
        SV(st)
        ok = CHART(c5, p5, sl, tp1, f"NIFTY 5m - {side}", str(ROOT / "chart_nifty.png"))
        cap = f"ENTRY NIFTY OPTION {side} - {et}\nOPTION: {opt} BUY\nSpot LIVE {N(p5)} Strike {N(strike)}\nPremium LIVE {N(prem)} IV {N(iv)}% OI {N(oi)}\nSL Prem {N(slp)} TP1 Prem {N(tpp)}\nSL {N(sl)} TP1 {N(tp1)}\n1H: {s1} 5M: {s5}\n4H: Trend {tr4} Support {N(sup)} Resistance {N(res)} Candle {cn} Pattern {pat}\nNews: {'Badi News' if news else 'Koi Badi News Nahi'}"
        if ok:
            TP(str(ROOT / "chart_nifty.png"), cap)
        else:
            TG(cap)
    except Exception as e:
        log.exception("Nifty %s", e)
def PROC(st, market, symbol):
    try:
        cc = GC(symbol, "5m", 150)
        if len(cc) < 50:
            return
        if market in st["pos"]:
            pos = st["pos"][market]
            latest = cc[-1]
            side = pos["side"]
            sl = pos["sl"]
            en = pos["entry"]
            tp1 = pos["tp1"]
            hit = False
            if side == "LONG" and latest["low"] <= sl:
                hit = True
            if side == "SHORT" and latest["high"] >= sl:
                hit = True
            if hit:
                pnl = (sl - en) * pos["quantity"] if side == "LONG" else (en - sl) * pos["quantity"]
                st["capital"] += pnl
                st["tr"].append({"pnl": pnl})
                del st["pos"][market]
                TG(f"TRADE CLOSED {market}\nEntry {en:.2f} Exit {sl:.2f}\nP&L {pnl:.2f}\nCapital {st['capital']:.2f}")
                return
            if not pos.get("tp1_hit"):
                if (side == "LONG" and latest["high"] >= tp1) or (side == "SHORT" and latest["low"] <= tp1):
                    pos["tp1_hit"] = True
                    pos["sl"] = en
                    TG(f"TP1 HIT: {market}\nSL moved to breakeven.")
            return
        cid = str(cc[-1]["time"])
        if st["lp"].get(market) == cid:
            return
        st["lp"][market] = cid
        emv = EMA([c["close"] for c in cc], 5)[-1]
        c1 = GC(symbol, "1h", 100)
        c4 = GC(symbol, "4h", 100)
        tr4, sup, res, cn, pat = A4(c4)
        s1 = SIDE(c1)
        live = cc[-1]
        prev = cc[-2]
        p5 = live["close"]
        s5 = None
        if p5 > emv and prev["close"] <= emv:
            s5 = "LONG"
        if p5 < emv and prev["close"] >= emv:
            s5 = "SHORT"
        if s5 is None or s1 != s5:
            return
        side = s5
        news = NB(st, market)
        if news:
            exp = "bullish" if side == "LONG" else "bearish"
            if news["bias"] != exp:
                return
        et = "INSTANT" if live["high"] > live["low"] and abs(live["close"] - live["open"]) / (live["high"] - live["low"]) > 0.6 else "CLOSE_WAIT"
        if et == "CLOSE_WAIT":
            if side == "LONG" and not (prev["close"] > emv):
                return
            if side == "SHORT" and not (prev["close"] < emv):
                return
        sl = prev["low"] if side == "LONG" else prev["high"]
        if side == "LONG" and sl >= p5:
            sl = p5 * 0.998
        if side == "SHORT" and sl <= p5:
            sl = p5 * 1.002
        risk = abs(p5 - sl)
        if risk <= 0:
            return
        tp1 = p5 + risk * 1.2 if side == "LONG" else p5 - risk * 1.2
        qty = min((st["capital"] * 0.01 / risk), st["capital"] / p5) if p5 > 0 else 0
        if qty <= 0:
            return
        st["pos"][market] = {"side": side, "entry": p5, "sl": sl, "tp1": tp1, "quantity": qty, "tp1_hit": False, "entry_type": et}
        SV(st)
        ok = CHART(cc, p5, sl, tp1, f"{market} 5m - {side}", str(ROOT / f"chart_{market}.png"))
        cap = f"ENTRY {market} {side} - {et}\nEn {p5:.2f} SL {sl:.2f} TP1 {tp1:.2f}\nQty {qty:.6f} EMA5 {emv:.2f}\n1H: {s1} 5M: {s5}\n4H: Trend {tr4} Support {sup:.2f} Resistance {res:.2f} Candle {cn} Pattern {pat}\nNews: {'Badi News' if news else 'Koi Badi News Nahi'}"
        if ok:
            TP(str(ROOT / f"chart_{market}.png"), cap)
        else:
            TG(cap)
    except Exception as e:
        log.exception("Market %s %s", market, e)
def MAIN():
    st = LS()
    try:
        dec = scan_and_analyze(st)
        for it in dec:
            a = it.get("analysis", {})
            if not a.get("relevant") or a.get("importance") != "high":
                continue
            if max(a.get("btc", {}).get("confidence", 0), a.get("gold", {}).get("confidence", 0)) < 80:
                continue
            TG(f"HIGH IMPACT NEWS\n\n{it.get('title','')}\n\n{a.get('summary','')}\n\nBTC: {a.get('btc',{}).get('bias')} GOLD: {a.get('gold',{}).get('bias')}\nSource: {it.get('url','')}")
        SV(st)
    except Exception:
        log.exception("News fail")
    NFT(st)
    SV(st)
    for m, sym in {"BTC": "BTCUSD", "GOLD": "GOLDUSD"}.items():
        PROC(st, m, sym)
        SV(st)
    SV(st)
    now = datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)
    today = now.strftime("%Y-%m-%d")
    if now.hour == 15 and 30 <= now.minute < 35 and st.get("nr") != today:
        done = st.get("nd", [])
        tot = len(done)
        wins = sum(1 for x in done if x.get("p", 0) > 0)
        net = sum(x.get("p", 0) for x in done)
        if tot == 0:
            TG("NIFTY DAILY REPORT - 3:30 PM\nAaj NIFTY me koi Trade nahi bana\nTotal 0 Win 0 Net P&L 0")
        else:
            TG(f"NIFTY DAILY REPORT - 3:30 PM\nTotal {tot} Win {wins} Net P&L {N(net)}")
        st["nd"] = []
        st["nr"] = today
        SV(st)
    if now.hour == 23 and now.minute < 10 and st.get("cr") != today:
        tr = st.get("tr", [])
        tot = len(tr)
        wins = sum(1 for x in tr if x.get("pnl", 0) > 0)
        net = sum(x.get("pnl", 0) for x in tr)
        if tot == 0:
            TG(f"DAILY REPORT - PAPER TRADE\nAaj BTC / GOLD me koi Trade nahi bana\nTotal 0 Win 0 Net P&L 0\nCapital {st['capital']:.2f}")
        else:
            TG(f"DAILY REPORT - PAPER TRADE\nTotal {tot} Win {wins} Net P&L {net:.2f}\nCapital {st['capital']:.2f}")
        st["tr"] = []
        st["cr"] = today
        SV(st)
if __name__ == "__main__":
    MAIN()
