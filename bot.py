
import os
import json
import logging
import requests
from pathlib import Path
from datetime import datetime, timezone, timedelta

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
TIMEFRAME = "5m"

# BTC Delta contract
MARKETS = {
    "BTC": "BTCUSD"
}

# Gold symbol: GitHub Actions variable GOLD_SYMBOL se set karo.
GOLD_SYMBOL = os.getenv("GOLD_SYMBOL", "").strip()

if GOLD_SYMBOL:
    MARKETS["GOLD"] = GOLD_SYMBOL

TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

log = logging.getLogger("HumanBot")

SESSION = requests.Session()
SESSION.headers.update({
    "Accept": "application/json",
    "User-Agent": "HumanPaperBot/1.0"
})


# =========================================================
# STATE MANAGEMENT
# =========================================================

def default_state():
    return {
        "capital": CAPITAL,
        "positions": {},
        "last_processed": {},
        "trades": [],
        "version": 2
    }


def load_state():
    if not STATE_FILE.exists():
        return default_state()

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, dict):
            return default_state()

        data.setdefault("capital", CAPITAL)
        data.setdefault("positions", {})
        data.setdefault("last_processed", {})
        data.setdefault("trades", [])
        data.setdefault("version", 2)

        return data

    except Exception:
        log.exception("State file could not be loaded")
        raise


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
            log.error("Telegram rejected message: %s", result)
            return False

        return True

    except requests.RequestException:
        log.exception("Telegram delivery failed")
        return False


# =========================================================
# DELTA EXCHANGE MARKET DATA
# =========================================================

def get_candles(symbol, resolution="5m", count=150):
    now = int(datetime.now(timezone.utc).timestamp())

    seconds = {
        "5m": 300,
        "15m": 900,
        "1h": 3600,
        "4h": 14400
    }

    interval = seconds.get(resolution)

    if interval is None:
        raise ValueError(f"Unsupported timeframe: {resolution}")

    start = now - interval * (count + 5)

    url = f"{BASE_URL}/v2/history/candles"

    response = SESSION.get(
        url,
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

    rows = payload.get("result", [])

    candles = []

    for row in rows:
        candles.append({
            "time": int(row["time"]),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row.get("volume", 0))
        })

    candles.sort(key=lambda x: x["time"])

    # Only fully completed candles.
    current_bucket = now - (now % interval)

    candles = [
        candle for candle in candles
        if candle["time"] + interval <= current_bucket
    ]

    return candles[-count:]


# =========================================================
# EMA
# =========================================================

def calculate_ema(values, period=5):
    if len(values) < period:
        return []

    multiplier = 2 / (period + 1)

    ema_values = [sum(values[:period]) / period]

    for price in values[period:]:
        previous = ema_values[-1]
        current = (
            (price - previous) * multiplier
            + previous
        )
        ema_values.append(current)

    return ema_values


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

    bullish = (
        close_1h[-1] > ema_1h[-1]
        and close_4h[-1] > ema_4h[-1]
    )

    bearish = (
        close_1h[-1] < ema_1h[-1]
        and close_4h[-1] < ema_4h[-1]
    )

    if bullish:
        return "LONG"

    if bearish:
        return "SHORT"

    return "NEUTRAL"


# =========================================================
# SUPPORT AND RESISTANCE
# =========================================================

def support_resistance(candles, lookback=30):
    recent = candles[-lookback:]

    if not recent:
        return None, None

    support = min(c["low"] for c in recent)
    resistance = max(c["high"] for c in recent)

    return support, resistance


# =========================================================
# CANDLE ANALYSIS
# =========================================================

def candle_description(candle):
    body = abs(candle["close"] - candle["open"])
    total = candle["high"] - candle["low"]

    if total <= 0:
        return "DOJI"

    body_ratio = body / total

    if body_ratio < 0.10:
        return "DOJI"

    if candle["close"] > candle["open"]:
        if body_ratio > 0.70:
            return "STRONG_BULLISH"
        return "BULLISH"

    if body_ratio > 0.70:
        return "STRONG_BEARISH"

    return "BEARISH"


def candle_analysis(candles):
    if len(candles) < 30:
        return None

    closes = [c["close"] for c in candles]
    ema_values = calculate_ema(closes, EMA_PERIOD)

    if not ema_values:
        return None

    # EMA list starts after the first EMA_PERIOD candles.
    ema_offset = len(closes) - len(ema_values)

    result = []

    for index, candle in enumerate(candles):
        ema_index = index - ema_offset

        if ema_index < 0:
            continue

        item = dict(candle)
        item["ema5"] = ema_values[ema_index]
        item["formation"] = candle_description(candle)

        result.append(item)

    return result
        
# =========================================================
# STRATEGY: EMA5 + CONFIRMATION + BREAKOUT
# =========================================================

def find_entry_signal(candles):
    """
    Candle 1: EMA5 ke upar/below close.
    Candle 2: Confirmation candle.
    Candle 3: Confirmation candle ka high/low break.
    """

    if len(candles) < 3:
        return None

    first = candles[-3]
    confirmation = candles[-2]
    trigger = candles[-1]

    # LONG setup
    if (
        first["close"] > first["ema5"]
        and confirmation["close"] > first["ema5"]
        and trigger["high"] >= confirmation["high"]
    ):
        return {
            "side": "LONG",
            "entry": confirmation["high"],
            "sl": confirmation["low"],
            "signal_time": trigger["time"],
            "confirmation_time": confirmation["time"]
        }

    # SHORT setup
    if (
        first["close"] < first["ema5"]
        and confirmation["close"] < first["ema5"]
        and trigger["low"] <= confirmation["low"]
    ):
        return {
            "side": "SHORT",
            "entry": confirmation["low"],
            "sl": confirmation["high"],
            "signal_time": trigger["time"],
            "confirmation_time": confirmation["time"]
        }

    return None


# =========================================================
# PAPER POSITION SIZING
# =========================================================

def calculate_quantity(capital, entry, stop_loss):
    risk_amount = capital * (RISK_PERCENT / 100)

    risk_per_unit = abs(entry - stop_loss)

    if risk_per_unit <= 0:
        return 0.0

    quantity = risk_amount / risk_per_unit

    # Do not use leverage or exceed available capital.
    max_quantity = capital / entry if entry > 0 else 0

    return max(0.0, min(quantity, max_quantity))


# =========================================================
# OPEN PAPER POSITION
# =========================================================

def open_position(state, market, signal):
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
        "opened_at": signal["signal_time"]
    }

    message = (
        f"🧪 PAPER TRADE OPENED\n\n"
        f"Market: {market}\n"
        f"Side: {signal['side']}\n"
        f"Entry: {entry:.4f}\n"
        f"Stop Loss: {sl:.4f}\n"
        f"TP1: {tp1:.4f}\n"
        f"Quantity: {quantity:.6f}\n"
        f"Risk budget: ₹{state['capital'] * RISK_PERCENT / 100:.2f}\n"
        f"Mode: PAPER ONLY"
    )

    telegram(message)
    log.info(message)

    return True


# =========================================================
# MANAGE OPEN PAPER POSITION
# =========================================================

def manage_position(state, market, candles):
    position = state["positions"].get(market)

    if not position or not candles:
        return

    latest = candles[-1]

    side = position["side"]
    entry = position["entry"]
    sl = position["sl"]
    tp1 = position["tp1"]
    quantity = position["quantity"]

    high = latest["high"]
    low = latest["low"]
    close = latest["close"]

    # LONG position
    if side == "LONG":

        if low <= sl:
            close_position(
                state, market, sl, "STOP LOSS HIT"
            )
            return

        if not position["tp1_hit"] and high >= tp1:
            position["tp1_hit"] = True
            position["sl"] = entry

            telegram(
                f"🎯 TP1 HIT\n"
                f"{market}\n"
                f"Price: {tp1:.4f}\n"
                f"SL moved to breakeven."
            )

        if position["tp1_hit"]:
            new_sl = latest["low"]

            if new_sl > position["sl"] and new_sl < close:
                position["sl"] = new_sl

    # SHORT position
    else:

        if high >= sl:
            close_position(
                state, market, sl, "STOP LOSS HIT"
            )
            return

        if not position["tp1_hit"] and low <= tp1:
            position["tp1_hit"] = True
            position["sl"] = entry

            telegram(
                f"🎯 TP1 HIT\n"
                f"{market}\n"
                f"Price: {tp1:.4f}\n"
                f"SL moved to breakeven."
            )

        if position["tp1_hit"]:
            new_sl = latest["high"]

            if new_sl < position["sl"] and new_sl > close:
                position["sl"] = new_sl


# =========================================================
# CLOSE PAPER POSITION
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

    message = (
        f"📊 PAPER TRADE CLOSED\n\n"
        f"Market: {market}\n"
        f"Reason: {reason}\n"
        f"Entry: {entry:.4f}\n"
        f"Exit: {exit_price:.4f}\n"
        f"Quantity: {quantity:.6f}\n"
        f"Gross P&L: {pnl:.2f}\n"
        f"Paper capital: {state['capital']:.2f}"
    )

    telegram(message)
    log.info(message)


# =========================================================
# MARKET PROCESSING
# =========================================================

def process_market(state, market, symbol):
    log.info("Processing %s (%s)", market, symbol)

    candles = get_candles(symbol, "5m", 150)

    if len(candles) < 30:
        log.warning("Not enough candles for %s", market)
        return

    # Manage existing position first.
    if market in state["positions"]:
        manage_position(state, market, candles)
        return

    # Do not process the same candle twice.
    candle_id = str(candles[-1]["time"])

    if state["last_processed"].get(market) == candle_id:
        log.info("Already processed candle: %s", market)
        return

    state["last_processed"][market] = candle_id

    analysis = candle_analysis(candles)

    if not analysis or len(analysis) < 3:
        return

    trend = higher_timeframe_trend(symbol)

    support, resistance = support_resistance(candles)

    signal = find_entry_signal(analysis)

    log.info(
        "%s trend=%s support=%s resistance=%s signal=%s",
        market, trend, support, resistance, signal
    )

    if not signal:
        return

    # Higher timeframe direction filter.
    if signal["side"] != trend:
        log.info("Signal rejected by higher timeframe filter")
        return

    open_position(state, market, signal)


# =========================================================
# MAIN
# =========================================================

def main():
    if os.getenv("TRADING_MODE", "PAPER").upper() != "PAPER":
        raise RuntimeError(
            "This bot supports PAPER mode only."
        )

    state = load_state()

    telegram(
        "🤖 Human Bot started\n"
        "Mode: PAPER ONLY\n"
        f"Capital: ₹{state['capital']:.2f}"
    )

    for market, symbol in MARKETS.items():
        try:
            process_market(state, market, symbol)
            save_state(state)

        except Exception as error:
            log.exception("Market error: %s", market)

            telegram(
                f"⚠️ BOT ERROR\n"
                f"Market: {market}\n"
                f"Error: {str(error)[:500]}"
            )

    save_state(state)

    log.info("Bot cycle completed.")


if __name__ == "__main__":
    main()
        
