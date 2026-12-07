import os
import json
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime
import pytz
from google import genai

PAIRS = {
    "XAUUSD": "GC=F",
    "EURUSD": "EURUSD=X",
    "BTCUSD": "BTC-USD"
}

TIMEFRAME = "15m"
STATE_FILE = "last_alerts.json"

TG_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TG_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")

def is_active_session(pair):
    if pair == "BTCUSD":
        return True
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    now = datetime.now(myt)
    if now.weekday() >= 5:
        return False
    return 15 <= now.hour <= 23

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {}

def save_state(state):
    with open(STATE_FILE, "w") as f:
        json.dump(state, f)

def check_pair(pair, ticker):
    df = yf.download(ticker, period="5d", interval=TIMEFRAME, progress=False)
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
        f"{emoji} MERSINGGUN: {direction} {pair} ({TIMEFRAME})\n"
        f"🎯 Entry: {price:.{decimals}f}\n"
        f"🛑 SL: {sl:.{decimals}f}\n"
        f"✅ TP1: {tp1:.{decimals}f}\n"
        f"🔥 TP2: {tp2:.{decimals}f}\n"
        f"🚀 TP3: {tp3:.{decimals}f}\n"
        f"📊 VIDYA Delta: {d_pct:+.1f}%\n"
        f"🕒 {now_str}"
    )

    if GEMINI_KEY:
        try:
            client = genai.Client(api_key=GEMINI_KEY)
            prompt = f"In 2 short sentences, give risk/pullback advice for {direction} {pair} ({TIMEFRAME}) at {price:.{decimals}f} with VIDYA Delta {d_pct:+.1f}%."
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            msg += f"\n\n🤖 AI Note: {resp.text.strip()}"
        except Exception:
            pass

    return {"direction": direction, "message": msg}

def send_telegram(text):
    if not TG_TOKEN or not TG_CHAT_ID:
        print("Missing Telegram credentials")
        return
    base = "https://" + "api.telegram.org" + "/bot"
    url = base + TG_TOKEN + "/sendMessage"
    resp = requests.post(url, json={"chat_id": TG_CHAT_ID, "text": text})
    print("Telegram response:", resp.status_code, resp.text)

if __name__ == "__main__":
    state = load_state()
    for pair, ticker in PAIRS.items():
        if not is_active_session(pair):
            print(f"Skipping {pair} (outside active session)")
            continue
        res = check_pair(pair, ticker)
        if res == "WAIT" or res is None:
            state[pair] = "WAIT"
            print(f"{pair}: No setup")
        elif isinstance(res, dict):
            if state.get(pair) != res["direction"]:
                send_telegram(res["message"])
                state[pair] = res["direction"]
                print(f"{pair}: Sent {res['direction']} alert!")
            else:
                print(f"{pair}: Already alerted {res['direction']}")
    save_state(state)
