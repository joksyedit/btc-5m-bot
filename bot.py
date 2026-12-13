import os
import json
import logging
import requests

from pathlib import Path
from datetime import datetime, timezone, timedelta

from news_engine import scan_and_analyze, get_news_bias

# =========================================================
# CONFIGURATION
# =========================================================

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state.json"

BASE_URL = "https://api.india.delta.exchange"

CAPITAL = 10000.0
RISK_PERCENT = 1.0
TP1_R = 1.2

EMA_PERIOD = 5

MARKETS = {
    "BTC": "BTCUSD"
}

GOLD_SYMBOL = os.getenv("GOLD_SYMBOL", "").strip()

if GOLD_SYMBOL:
    MARKETS["GOLD"] = GOLD_SYMBOL

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

NEWS_MAX_AGE_HOURS = 6
NEWS_MIN_CONFIDENCE = 60

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

log = logging.getLogger("HumanBot")

SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/json",
    "User-Agent": "HumanPaperBot/2.0"
})


# =========================================================
# STATE
# =========================================================

def default_state():
    return {
        "capital": CAPITAL,
        "positions": {},
        "last_processed": {},
        "trades": [],
        "processed_news": [],
        "news_analysis": [],
        "version": 3
    }


def load_state():
    if not STATE_FILE.exists():
        return default_state()

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        raise ValueError("Invalid state.json")

    defaults = default_state()

    for key, value in defaults.items():
        data.setdefault(key, value)

    return data


def save_state(state):
    temp_file = STATE_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    os.replace(temp_file, STATE_FILE)


# =========================================================
# TELEGRAM
# =========================================================

def telegram(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        log.warning("Telegram credentials missing")
        return False

    url = (
        f"https://api.telegram.org/"
        f"bot{TELEGRAM_TOKEN}/sendMessage"
    )

    try:
        response = SESSION.post(
            url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message
            },
            timeout=20
        )

        response.raise_for_status()

        result = response.json()

        if not result.get("ok"):
            log.error("Telegram rejected message")
            return False

        return True

    except requests.RequestException:
        log.exception("Telegram delivery failed")
        return False


# =========================================================
# DELTA MARKET DATA
# =========================================================

def get_candles(symbol, resolution="5m", count=150):

    now = int(datetime.now(timezone.utc).timestamp())

    intervals = {
        "5m": 300,
        "1h": 3600,
        "4h": 14400
    }

    interval = intervals.get(resolution)

    if interval is None:
        raise ValueError("Unsupported timeframe")

    start = now - interval * (count + 5)

    response = SESSION.get(
        f"{BASE_URL}/v2/history/candles",
        params={
            "resolution": resolution,
            "symbol": symbol,
            "start": start,
            "end": now
        },
        timeout=20
    )

    response.raise_for_status()

    payload = response.json()

    if not payload.get("success"):
        raise RuntimeError(f"Delta API error: {payload}")

    candles = []

    for row in payload.get("result", []):
        candles.append({
            "time": int(row["time"]),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row.get("volume", 0))
        })

    candles.sort(key=lambda x: x["time"])

    # Completed candles only.
    current_bucket = now - (now % interval)

    candles = [
        c for c in candles
        if c["time"] + interval <= current_bucket
    ]

    return candles[-count:]


# =========================================================
# EMA
# =========================================================

def calculate_ema(values, period=5):

    if len(values) < period:
        return []

    multiplier = 2 / (period + 1)

    result = [sum(values[:period]) / period]

    for price in values[period:]:
        previous = result[-1]

        result.append(
            (price - previous) * multiplier + previous
        )

    return result


def candle_analysis(candles):

    closes = [c["close"] for c in candles]

    ema_values = calculate_ema(
        closes,
        EMA_PERIOD
    )

    if not ema_values:
        return []

    offset = len(closes) - len(ema_values)

    result = []

    for index, candle in enumerate(candles):

        ema_index = index - offset

        if ema_index < 0:
            continue

        item = dict(candle)
        item["ema5"] = ema_values[ema_index]

        result.append(item)

    return result


# =========================================================
# HIGHER TIMEFRAME TREND
# =========================================================

def higher_timeframe_trend(symbol):

    candles_1h = get_candles(symbol, "1h", 100)
    candles_4h = get_candles(symbol, "4h", 100)

    if len(candles_1h) < 30 or len(candles_4h) < 30:
        return "NEUTRAL"

    close_1h = [c["close"] for c in candles_1h]
    close_4h = [c["close"] for c in candles_4h]

    ema_1h = calculate_ema(close_1h, 20)
    ema_4h = calculate_ema(close_4h, 20)

    if not ema_1h or not ema_4h:
        return "NEUTRAL"

    if (
        close_1h[-1] > ema_1h[-1]
        and close_4h[-1] > ema_4h[-1]
    ):
        return "LONG"

    if (
        close_1h[-1] < ema_1h[-1]
        and close_4h[-1] < ema_4h[-1]
    ):
        return "SHORT"

    return "NEUTRAL"


# =========================================================
# EMA5 CONFIRMATION + BREAKOUT
# =========================================================

def find_entry_signal(candles):

    if len(candles) < 3:
        return None

    first = candles[-3]
    confirmation = candles[-2]
    trigger = candles[-1]

    # LONG
    if (
        first["close"] > first["ema5"]
        and trigger["high"] >= confirmation["high"]
    ):
        return {
            "side": "LONG",
            "entry": confirmation["high"],
            "sl": confirmation["low"],
            "signal_time": trigger["time"]
        }

    # SHORT
    if (
        first["close"] < first["ema5"]
        and trigger["low"] <= confirmation["low"]
    ):
        return {
            "side": "SHORT",
            "entry": confirmation["low"],
            "sl": confirmation["high"],
            "signal_time": trigger["time"]
        }

    return None


# =========================================================
# FRESH NEWS FILTER
# =========================================================

def recent_news(state):

    cutoff = datetime.now(timezone.utc) - timedelta(
        hours=NEWS_MAX_AGE_HOURS
    )

    valid = []

    for item in state.get("news_analysis", []):

        try:
            analyzed_at = datetime.fromisoformat(
                item["analyzed_at"].replace("Z", "+00:00")
            )

            if analyzed_at < cutoff:
                continue

            valid.append(item)

        except (KeyError, ValueError, TypeError):
            continue

    return valid


def hybrid_news_bias(state, asset):

    news_items = recent_news(state)

    bias = get_news_bias(news_items, asset)

    if bias.get("bias") not in ("bullish", "bearish"):
        return None

    if int(bias.get("confidence", 0)) < NEWS_MIN_CONFIDENCE:
        return None

    return bias


# =========================================================
# POSITION SIZING
# =========================================================

def calculate_quantity(capital, entry, stop_loss):

    risk_amount = capital * RISK_PERCENT / 100

    risk_per_unit = abs(entry - stop_loss)

    if risk_per_unit <= 0:
        return 0.0

    quantity = risk_amount / risk_per_unit

    max_quantity = capital / entry if entry > 0 else 0

    return max(0.0, min(quantity, max_quantity))
        
# =========================================================
# OPEN PAPER POSITION
# =========================================================

def open_position(state, market, signal, news):

    if market in state["positions"]:
        return False

    entry = float(signal["entry"])
    sl = float(signal["sl"])

    if entry <= 0 or sl <= 0:
        return False

    if signal["side"] == "LONG" and sl >= entry:
        return False

    if signal["side"] == "SHORT" and sl <= entry:
        return False

    quantity = calculate_quantity(
        state["capital"],
        entry,
        sl
    )

    if quantity <= 0:
        return False

    risk = abs(entry - sl)

    tp1 = (
        entry + risk * TP1_R
        if signal["side"] == "LONG"
        else entry - risk * TP1_R
    )

    state["positions"][market] = {
        "side": signal["side"],
        "entry": entry,
        "sl": sl,
        "initial_sl": sl,
        "tp1": tp1,
        "quantity": quantity,
        "risk": risk,
        "tp1_hit": False,
        "opened_at": signal["signal_time"],
        "news_title": news.get("title", ""),
        "news_bias": news.get("bias", "")
    }

    message = (
        f"🧪 HYBRID PAPER TRADE\n\n"
        f"Market: {market}\n"
        f"Side: {signal['side']}\n"
        f"Entry: {entry:.4f}\n"
        f"SL: {sl:.4f}\n"
        f"TP1: {tp1:.4f}\n"
        f"Quantity: {quantity:.6f}\n\n"
        f"News bias: {news['bias']}\n"
        f"AI confidence: {news['confidence']}%\n"
        f"News: {news.get('title', '')}\n\n"
        f"Mode: PAPER ONLY"
    )

    telegram(message)

    log.info("Paper position opened: %s", market)

    return True


# =========================================================
# CLOSE POSITION
# =========================================================

def close_position(state, market, exit_price, reason):

    position = state["positions"].get(market)

    if not position:
        return

    entry = position["entry"]
    quantity = position["quantity"]

    if position["side"] == "LONG":
        pnl = (exit_price - entry) * quantity
    else:
        pnl = (entry - exit_price) * quantity

    state["capital"] += pnl

    trade = {
        "market": market,
        "side": position["side"],
        "entry": entry,
        "exit": exit_price,
        "quantity": quantity,
        "pnl": pnl,
        "reason": reason,
        "closed_at": datetime.now(timezone.utc).isoformat()
    }

    state["trades"].append(trade)

    del state["positions"][market]

    telegram(
        f"📊 PAPER TRADE CLOSED\n\n"
        f"Market: {market}\n"
        f"Reason: {reason}\n"
        f"Entry: {entry:.4f}\n"
        f"Exit: {exit_price:.4f}\n"
        f"P&L: {pnl:.4f}\n"
        f"Capital: {state['capital']:.2f}\n"
        f"Mode: PAPER ONLY"
    )


# =========================================================
# MANAGE OPEN POSITION
# =========================================================

def manage_position(state, market, candles):

    position = state["positions"].get(market)

    if not position or not candles:
        return

    latest = candles[-1]

    side = position["side"]
    sl = position["sl"]
    entry = position["entry"]
    tp1 = position["tp1"]

    high = latest["high"]
    low = latest["low"]
    close = latest["close"]

    if side == "LONG":

        if low <= sl:
            close_position(state, market, sl, "STOP LOSS HIT")
            return

        if not position["tp1_hit"] and high >= tp1:

            position["tp1_hit"] = True
            position["sl"] = entry

            telegram(
                f"🎯 TP1 HIT: {market}\n"
                f"SL moved to breakeven."
            )

        if position["tp1_hit"]:

            new_sl = latest["low"]

            if new_sl > position["sl"] and new_sl < close:
                position["sl"] = new_sl

    else:

        if high >= sl:
            close_position(state, market, sl, "STOP LOSS HIT")
            return

        if not position["tp1_hit"] and low <= tp1:

            position["tp1_hit"] = True
            position["sl"] = entry

            telegram(
                f"🎯 TP1 HIT: {market}\n"
                f"SL moved to breakeven."
            )

        if position["tp1_hit"]:

            new_sl = latest["high"]

            if new_sl < position["sl"] and new_sl > close:
                position["sl"] = new_sl


# =========================================================
# PROCESS MARKET: NEWS + TECHNICAL
# =========================================================

def process_market(state, market, symbol):

    log.info("Processing %s", market)

    candles = get_candles(symbol, "5m", 150)

    if len(candles) < 30:
        log.warning("Insufficient candles: %s", market)
        return

    if market in state["positions"]:
        manage_position(state, market, candles)
        return

    candle_id = str(candles[-1]["time"])

    if state["last_processed"].get(market) == candle_id:
        return

    # Mark candle only after processing attempt.
    analysis = candle_analysis(candles)

    if len(analysis) < 3:
        return

    signal = find_entry_signal(analysis)

    if not signal:
        state["last_processed"][market] = candle_id
        return

    trend = higher_timeframe_trend(symbol)

    if signal["side"] != trend:
        log.info("%s rejected: higher timeframe mismatch", market)
        state["last_processed"][market] = candle_id
        return

    news = hybrid_news_bias(state, market)

    if not news:
        log.info("%s rejected: no qualifying fresh news", market)
        state["last_processed"][market] = candle_id
        return

    expected_bias = (
        "bullish"
        if signal["side"] == "LONG"
        else "bearish"
    )

    if news["bias"] != expected_bias:
        log.info("%s rejected: news and technical conflict", market)
        state["last_processed"][market] = candle_id
        return

    opened = open_position(
        state,
        market,
        signal,
        news
    )

    state["last_processed"][market] = candle_id

    if opened:
        log.info("Hybrid trade opened: %s", market)


# =========================================================
# MAIN
# =========================================================

def main():

    if os.getenv("TRADING_MODE", "PAPER").upper() != "PAPER":
        raise RuntimeError("PAPER mode only")

    state = load_state()

    # Scan and analyze fresh news.
    try:
        decisions = scan_and_analyze(state)

        for item in decisions:

            analysis = item.get("analysis", {})

            if not analysis.get("relevant"):
                continue

            if analysis.get("importance") != "high":
                continue

            telegram(
                f"📰 HIGH IMPACT NEWS\n\n"
                f"{item.get('title', '')}\n\n"
                f"AI Summary:\n"
                f"{analysis.get('summary', '')}\n\n"
                f"BTC: {analysis.get('btc', {}).get('bias')}\n"
                f"GOLD: {analysis.get('gold', {}).get('bias')}\n\n"
                f"Source: {item.get('url', '')}"
            )

        save_state(state)

    except Exception:
        log.exception("News engine failed")

    # Process BTC and GOLD.
    if not MARKETS:
        log.error("No markets configured. GOLD_SYMBOL is missing.")
        telegram("⚠️ No market symbols configured.")
        return

    for market, symbol in MARKETS.items():

        try:
            process_market(state, market, symbol)
            save_state(state)

        except Exception as error:

            log.exception("Market error: %s", market)

            telegram(
                f"⚠️ BOT ERROR\n"
                f"Market: {market}\n"
                f"Error: {str(error)[:400]}"
            )

    save_state(state)

    log.info("Paper trading cycle completed.")


if __name__ == "__main__":
    main()
                
