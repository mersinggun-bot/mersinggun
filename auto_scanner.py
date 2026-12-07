import os
import json
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime
import pytz

ALL_PAIRS = {
    "XAUUSD": "GC=F",
    "EURUSD": "EURUSD=X",
    "BTCUSD": "BTC-USD"
}

CONFIG_FILE = "bot_config.json"
STATE_FILE = "last_alerts.json"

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

def is_active_session(pair, use_filter):
    if not use_filter or pair == "BTCUSD":
        return True
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    now = datetime.now(myt)
    if now.weekday() >= 5:
        return False
    return 15 <= now.hour <= 23

def check_pair(pair, ticker, timeframe):
    period = "5d" if timeframe == "15m" else "2mo"
    df = yf.download(ticker, period=period, interval=timeframe, progress=False)
    if df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    tr = pd.concat([
        df['High'] - df['Low'],
        (df['High'] - df['Close'].shift()).abs(),
        (df['Low'] - df['Close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['ATR'] = tr.rolling(14).mean()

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
        if i > 0 and df['Trend'].iloc[i] != df['Trend'].iloc[i-1]:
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
    price = float(latest['Close'])
    atr = float(latest['ATR'])
    v_trend = int(latest['Trend'])
    d_pct = float(latest['Delta'])

    if v_trend == 1 and d_pct >= 30.0:
        direction = "BUY"
    elif v_trend == -1 and d_pct <= -30.0:
        direction = "SELL"
    else:
        return "WAIT"

    decimals = 4 if pair == "EURUSD" else 2
    sl_dist = 1.5 * atr
    if direction == "BUY":
        sl, tp1, tp2, tp3, emoji = price - sl_dist, price + sl_dist, price + 2*sl_dist, price + 3*sl_dist, "🟢"
    else:
        sl, tp1, tp2, tp3, emoji = price + sl_dist, price - sl_dist, price - 2*sl_dist, price - 3*sl_dist, "🔴"

    myt = pytz.timezone("Asia/Kuala_Lumpur")
    now_str = datetime.now(myt).strftime("%d %b %Y, %I:%M %p MYT")

    msg = (
        f"{emoji} MERSINGGUN: {direction} {pair} ({timeframe})\n"
        f"🎯 Entry: {price:.{decimals}f}\n"
        f"🛑 SL: {sl:.{decimals}f}\n"
        f"✅ TP1: {tp1:.{decimals}f}\n"
        f"🔥 TP2: {tp2:.{decimals}f}\n"
        f"🚀 TP3: {tp3:.{decimals}f}\n"
        f"📊 VIDYA Delta: {d_pct:+.1f}%\n"
        f"🕒 {now_str}"
    )
    return {"direction": direction, "message": msg}

def send_telegram(text):
    if not TG_TOKEN or not TG_CHAT_ID:
        return
    base = "https://" + "api.telegram.org" + "/bot"
    url = base + TG_TOKEN + "/sendMessage"
    requests.post(url, json={"chat_id": TG_CHAT_ID, "text": text})

if __name__ == "__main__":
    cfg = load_json(CONFIG_FILE, {"bot_active": True, "timeframe": "15m", "pairs": ["XAUUSD", "EURUSD", "BTCUSD"], "session_filter": True})
    if not cfg.get("bot_active", True):
        print("⏸️ Mersinggun is PAUSED via Remote Control App.")
        exit(0)

    tf = cfg.get("timeframe", "15m")
    active_pairs = cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"])
    use_filter = cfg.get("session_filter", True)
    state = load_json(STATE_FILE, {})

    for pair in active_pairs:
        ticker = ALL_PAIRS.get(pair)
        if not ticker:
            continue
        if not is_active_session(pair, use_filter):
            print(f"Skipping {pair} (outside active MYT session)")
            continue
        res = check_pair(pair, ticker, tf)
        if res == "WAIT" or res is None:
            state[pair] = "WAIT"
            print(f"{pair} ({tf}): No setup")
        elif isinstance(res, dict):
            if state.get(pair) != res["direction"]:
                send_telegram(res["message"])
                state[pair] = res["direction"]
                print(f"{pair} ({tf}): Sent {res['direction']} alert!")
            else:
                print(f"{pair} ({tf}): Already alerted {res['direction']}")
    save_json(STATE_FILE, state)
