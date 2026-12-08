import os
import time
import json
import requests
import pandas as pd
from datetime import datetime
import pytz
from tvDatafeed import TvDatafeed, Interval

# Exact TradingView Symbols & Exchanges (19 Pairs)
TV_PAIRS = {
    # Gold & Crypto (24/7)
    "XAUUSD": ("XAUUSD", "OANDA"),
    "BTCUSD": ("BTCUSDT", "BINANCE"),
    "ETHUSD": ("ETHUSDT", "BINANCE"),
    "SOLUSD": ("SOLUSDT", "BINANCE"),
    "XRPUSD": ("XRPUSDT", "BINANCE"),
    "BNBUSD": ("BNBUSDT", "BINANCE"),
    # Major Forex Pairs
    "EURUSD": ("EURUSD", "OANDA"),
    "GBPUSD": ("GBPUSD", "OANDA"),
    "USDJPY": ("USDJPY", "OANDA"),
    "USDCHF": ("USDCHF", "OANDA"),
    "AUDUSD": ("AUDUSD", "OANDA"),
    "USDCAD": ("USDCAD", "OANDA"),
    "NZDUSD": ("NZDUSD", "OANDA"),
    # JPY Cross Pairs
    "GBPJPY": ("GBPJPY", "OANDA"),
    "EURJPY": ("EURJPY", "OANDA"),
    "AUDJPY": ("AUDJPY", "OANDA"),
    "CADJPY": ("CADJPY", "OANDA"),
    "CHFJPY": ("CHFJPY", "OANDA"),
    "NZDJPY": ("NZDJPY", "OANDA")
}

CRYPTO_PAIRS = {"BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"}

# Pre-Assigned Strategy Routing
VIDYA_PAIRS = {"XAUUSD", "BTCUSD", "ETHUSD", "USDJPY", "GBPJPY", "EURJPY", "AUDJPY"}
SQUEEZE_PAIRS = {
    "SOLUSD", "XRPUSD", "BNBUSD",
    "EURUSD", "GBPUSD", "USDCAD", "USDCHF", "AUDUSD", "NZDUSD",
    "CADJPY", "CHFJPY", "NZDJPY"
}

# Smart Auto Timeframes (15m for fast movers, 1h for smoother Forex & altcoins)
FAST_15M_PAIRS = {"XAUUSD", "BTCUSD", "ETHUSD", "EURUSD", "GBPUSD", "USDJPY", "GBPJPY", "EURJPY"}

TV_INTERVALS = {
    "15m": Interval.in_15_minute,
    "1h": Interval.in_1_hour,
    "4h": Interval.in_4_hour
}

CONFIG_FILE = "bot_config.json"
STATE_FILE = "last_alerts.json"
STATS_FILE = "weekly_stats.json"
SCOREBOARD_TXT = "scoreboard.txt"

TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return default

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

def get_current_week_id():
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    iso = datetime.now(myt).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"

def init_weekly_stats():
    week_id = get_current_week_id()
    default_pairs = {p: {"wins": 0, "losses": 0, "active_trade": None} for p in TV_PAIRS}
    default_stats = {
        "week_id": week_id,
        "pairs": default_pairs,
        "last_week": None
    }
    stats = load_json(STATS_FILE, default_stats)

    if stats.get("week_id") != week_id:
        old_pairs = {}
        for p in TV_PAIRS:
            old_p = stats.get("pairs", {}).get(p, {"wins": 0, "losses": 0})
            old_pairs[p] = {"wins": old_p.get("wins", 0), "losses": old_p.get("losses", 0)}
        stats["last_week"] = {
            "week_id": stats.get("week_id", "Previous"),
            "pairs": old_pairs
        }
        stats["week_id"] = week_id
        for p in TV_PAIRS:
            curr_active = stats.get("pairs", {}).get(p, {}).get("active_trade")
            stats["pairs"][p] = {"wins": 0, "losses": 0, "active_trade": curr_active}

    for p in TV_PAIRS:
        if p not in stats["pairs"]:
            stats["pairs"][p] = {"wins": 0, "losses": 0, "active_trade": None}
    return stats

def format_scoreboard_text(stats):
    week_label = stats.get("week_id", get_current_week_id())
    lines = [
        f"📊 MERSINGGUN SCOREBOARD ({week_label})",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in TV_PAIRS:
        p_data = stats["pairs"].get(pair, {"wins": 0, "losses": 0})
        w, l = p_data.get("wins", 0), p_data.get("losses", 0)
        tot = w + l
        rate = round((w / tot) * 100) if tot > 0 else 0
        tot_w += w
        tot_l += l
        lines.append(f"• {pair}: {w}W - {l}L ({rate}%)")

    overall_tot = tot_w + tot_l
    overall_rate = round((tot_w / overall_tot) * 100) if overall_tot > 0 else 0
    lines.extend([
        "────────────────────",
        f"🏆 TOTAL: {tot_w}W - {tot_l}L ({overall_rate}%)"
    ])
    return "\n".join(lines)

def is_active_session(pair, use_filter):
    if not use_filter or pair in CRYPTO_PAIRS:
        return True
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    now = datetime.now(myt)
    if now.weekday() >= 5:
        return False
    return 15 <= now.hour <= 23

def get_pair_timeframe(pair, cfg):
    if cfg.get("smart_auto_tf", True):
        return "15m" if pair in FAST_15M_PAIRS else "1h"
    return cfg.get("timeframe", "15m")

def get_decimals(pair):
    if "JPY" in pair:
        return 3
    if pair in {"XAUUSD", "BTCUSD", "ETHUSD", "SOLUSD", "BNBUSD"}:
        return 2
    return 4

def run_vidya_strategy(df):
    length, mom_len = 10, 14
    mom = df['Close'].diff()
    pos_mom = mom.where(mom > 0, 0).rolling(mom_len).sum()
    neg_mom = (-mom.where(mom < 0, 0)).rolling(mom_len).sum()
    cmo = ((pos_mom - neg_mom) / (pos_mom + neg_mom + 1e-9)).abs()
    alpha = 2 / (length + 1)

    vidya = [df['Close'].iloc[0]]
    for i in range(1, len(df)):
        k = alpha * cmo.iloc[i] if not pd.isna(cmo.iloc[i]) else 0
        vidya.append(k * df['Close'].iloc[i] + (1 - k) * vidya[-1])
    df['VIDYA'] = vidya
    df['Upper'] = df['VIDYA'] + (df['ATR'] * 1.5)
    df['Lower'] = df['VIDYA'] - (df['ATR'] * 1.5)

    trend, curr_t = [], 1
    for i in range(len(df)):
        if df['Close'].iloc[i] > df['Upper'].iloc[i]:
            curr_t = 1
        elif df['Close'].iloc[i] < df['Lower'].iloc[i]:
            curr_t = -1
        trend.append(curr_t)
    df['Trend'] = trend

    up_vol, down_vol, deltas = 0.0, 0.0, []
    for i in range(len(df)):
        if i > 0 and df['Trend'].iloc[i] != df['Trend'].iloc[i - 1]:
            up_vol, down_vol = 0.0, 0.0
        vol = float(df['Volume'].iloc[i])
        if df['Close'].iloc[i] >= df['Open'].iloc[i]:
            up_vol += vol
        else:
            down_vol += vol
        tot = up_vol + down_vol
        deltas.append(((up_vol - down_vol) / tot * 100) if tot > 0 else 0.0)
    df['Delta'] = deltas

    latest = df.iloc[-1]
    v_trend = int(latest['Trend'])
    d_pct = float(latest['Delta'])

    if v_trend == 1 and d_pct >= 30.0:
        return "BUY", f"VIDYA Delta: {d_pct:+.1f}%"
    elif v_trend == -1 and d_pct <= -30.0:
        return "SELL", f"VIDYA Delta: {d_pct:+.1f}%"
    return "WAIT", ""

def run_bollinger_squeeze_strategy(df):
    df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()

    bb_mid = df['Close'].rolling(20).mean()
    bb_std = df['Close'].rolling(20).std()
    df['BB_Upper'] = bb_mid + (2.0 * bb_std)
    df['BB_Lower'] = bb_mid - (2.0 * bb_std)

    kc_mid = df['Close'].ewm(span=20, adjust=False).mean()
    df['KC_Upper'] = kc_mid + (1.5 * df['ATR'])
    df['KC_Lower'] = kc_mid - (1.5 * df['ATR'])

    df['Squeeze'] = (df['BB_Upper'] < df['KC_Upper']) & (df['BB_Lower'] > df['KC_Lower'])

    highest_high = df['High'].rolling(20).max()
    lowest_low = df['Low'].rolling(20).min()
    midline = (highest_high + lowest_low) / 2.0
    df['Mom'] = df['Close'] - ((midline + bb_mid) / 2.0)

    if len(df) < 25:
        return "WAIT", ""

    latest = df.iloc[-1]
    recent_squeeze = df['Squeeze'].iloc[-4:-1].any()
    close_p = float(latest['Close'])
    ema50 = float(latest['EMA50'])
    bb_up = float(latest['BB_Upper'])
    bb_low = float(latest['BB_Lower'])
    mom_val = float(latest['Mom'])

    if recent_squeeze and close_p > bb_up and close_p > ema50 and mom_val > 0:
        return "BUY", "Bollinger Squeeze Breakout (+EMA50)"
    elif recent_squeeze and close_p < bb_low and close_p < ema50 and mom_val < 0:
        return "SELL", "Bollinger Squeeze Breakout (-EMA50)"
    return "WAIT", ""

def check_pair(tv, pair, symbol, exchange, tf_str, stats, is_ticked):
    tv_int = TV_INTERVALS.get(tf_str, Interval.in_15_minute)
    df = tv.get_hist(symbol=symbol, exchange=exchange, interval=tv_int, n_bars=250)
    if df is None or df.empty:
        return None

    df = df.rename(columns={
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "volume": "Volume"
    })

    p_stats = stats["pairs"][pair]
    active = p_stats.get("active_trade")
    latest_high = float(df['High'].iloc[-1])
    latest_low = float(df['Low'].iloc[-1])
    outcome_msg = None

    if active:
        if active["direction"] == "BUY":
            if latest_high >= active["tp1"]:
                p_stats["wins"] += 1
                p_stats["active_trade"] = None
                outcome_msg = f"✅ WIN ({pair} BUY hit TP1 @ {active['tp1']})"
            elif latest_low <= active["sl"]:
                p_stats["losses"] += 1
                p_stats["active_trade"] = None
                outcome_msg = f"❌ LOSS ({pair} BUY hit SL @ {active['sl']})"
        elif active["direction"] == "SELL":
            if latest_low <= active["tp1"]:
                p_stats["wins"] += 1
                p_stats["active_trade"] = None
                outcome_msg = f"✅ WIN ({pair} SELL hit TP1 @ {active['tp1']})"
            elif latest_high >= active["sl"]:
                p_stats["losses"] += 1
                p_stats["active_trade"] = None
                outcome_msg = f"❌ LOSS ({pair} SELL hit SL @ {active['sl']})"

    if not is_ticked:
        return {"status": "UNTICKED", "outcome": outcome_msg}

    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift()).abs(),
        (df['Low'] - df['Close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['ATR'] = tr.rolling(14).mean()

    if pair in SQUEEZE_PAIRS:
        strategy_name = "Bollinger Squeeze"
        direction, detail_str = run_bollinger_squeeze_strategy(df)
    else:
        strategy_name = "Volumatic VIDYA"
        direction, detail_str = run_vidya_strategy(df)

    if direction == "WAIT":
        return {"status": "WAIT", "outcome": outcome_msg}

    latest = df.iloc[-1]
    price = float(latest['Close'])
    atr = float(latest['ATR'])
    decimals = get_decimals(pair)
    sl_dist = 1.5 * atr

    if direction == "BUY":
        sl, tp1, tp2, tp3, emoji = price - sl_dist, price + sl_dist, price + 2 * sl_dist, price + 3 * sl_dist, "🟢"
    else:
        sl, tp1, tp2, tp3, emoji = price + sl_dist, price - sl_dist, price - 2 * sl_dist, price - 3 * sl_dist, "🔴"

    myt = pytz.timezone("Asia/Kuala_Lumpur")
    now_str = datetime.now(myt).strftime("%d %b %Y, %I:%M %p MYT")

    msg = (
        f"{emoji} MERSINGGUN: {direction} {pair} ({tf_str})\n"
        f"⚙️ Strategy: {strategy_name}\n"
        f"📡 Chart: {exchange}:{symbol}\n"
        f"🎯 Entry: {price:.{decimals}f}\n"
        f"🛑 SL: {sl:.{decimals}f}\n"
        f"✅ TP1: {tp1:.{decimals}f}\n"
        f"🔥 TP2: {tp2:.{decimals}f}\n"
        f"🚀 TP3: {tp3:.{decimals}f}\n"
        f"📊 {detail_str}\n"
        f"🕒 {now_str}"
    )
    return {
        "status": "SIGNAL",
        "direction": direction,
        "message": msg,
        "outcome": outcome_msg,
        "trade_levels": {
            "direction": direction,
            "entry": round(price, decimals),
            "sl": round(sl, decimals),
            "tp1": round(tp1, decimals)
        }
    }

def send_telegram(text, with_copy_button=False):
    if not TG_TOKEN or not TG_CHAT_ID:
        return
    base = "https://" + "api." + "telegram.org" + "/bot"
    url = base + TG_TOKEN + "/sendMessage"
    payload = {"chat_id": TG_CHAT_ID, "text": text}
    if with_copy_button:
        payload["reply_markup"] = {
            "inline_keyboard": [[
                {
                    "text": "📋 Copy Scoreboard",
                    "copy_text": {"text": text}
                }
            ]]
        }
    requests.post(url, json=payload)

if __name__ == "__main__":
    default_active = [
        "XAUUSD", "BTCUSD", "ETHUSD",
        "EURUSD", "GBPUSD", "USDJPY",
        "GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"
    ]
    cfg = load_json(CONFIG_FILE, {
        "bot_active": True,
        "smart_auto_tf": True,
        "timeframe": "15m",
        "pairs": default_active,
        "session_filter": True
    })
    if not cfg.get("bot_active", True):
        print("⏸️ Mersinggun is PAUSED via Remote Control App.")
        exit(0)

    active_pairs = set(cfg.get("pairs", default_active))
    use_filter = cfg.get("session_filter", True)
    state = load_json(STATE_FILE, {})
    stats = init_weekly_stats()
    scoreboard_updated = False

    tv = TvDatafeed()

    for pair, info in TV_PAIRS.items():
        is_ticked = pair in active_pairs
        has_open_trade = stats["pairs"].get(pair, {}).get("active_trade") is not None

        if not is_ticked and not has_open_trade:
            continue

        symbol, exchange = info
        tf = get_pair_timeframe(pair, cfg)

        if is_ticked and not has_open_trade and not is_active_session(pair, use_filter):
            print(f"Skipping {pair} (outside active MYT session)")
            continue

        # 0.5s safety pause to avoid TradingView rate-limiting
        time.sleep(0.5)

        res = check_pair(tv, pair, symbol, exchange, tf, stats, is_ticked)
        if res is None:
            print(f"{pair} ({exchange}:{symbol} {tf}): No data")
            continue

        if res.get("outcome"):
            scoreboard_updated = True
            print(res["outcome"])

        if res["status"] in ("WAIT", "UNTICKED"):
            state[pair] = "WAIT"
            if res["status"] == "WAIT":
                print(f"{pair} ({exchange}:{symbol} {tf}): No setup")
        elif res["status"] == "SIGNAL":
            if state.get(pair) != res["direction"]:
                send_telegram(res["message"])
                state[pair] = res["direction"]
                stats["pairs"][pair]["active_trade"] = res["trade_levels"]
                print(f"{pair} ({exchange}:{symbol} {tf}): Sent {res['direction']} alert!")
            else:
                print(f"{pair} ({exchange}:{symbol} {tf}): Already alerted {res['direction']}")

    scoreboard_text = format_scoreboard_text(stats)
    with open(SCOREBOARD_TXT, "w") as f:
        f.write(scoreboard_text)

    if scoreboard_updated:
        send_telegram(scoreboard_text, with_copy_button=True)

    save_json(STATE_FILE, state)
    save_json(STATS_FILE, stats)
