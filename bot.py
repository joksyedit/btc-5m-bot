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
def QTY(cap, p, sl):
    risk = abs(p - sl)
    if risk <= 0:
        return 0
    return min(cap * 0.01 / risk, cap / p) if p > 0 else 0
