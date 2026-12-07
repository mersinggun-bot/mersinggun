import os
import json
from datetime import datetime
import pytz
import streamlit as st

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"
PAIRS = ["XAUUSD", "EURUSD", "BTCUSD"]

st.set_page_config(page_title="Mersinggun Bot Remote", page_icon="📊", layout="centered")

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

def format_scoreboard_text(stats):
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    week_num = datetime.now(myt).isocalendar()[1]
    lines = [
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in PAIRS:
        p_data = stats.get("pairs", {}).get(pair, {"wins": 0, "losses": 0})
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

st.title("📡 Mersinggun Remote Control")

# --- 1. BOT CONFIGURATION (WITH PAIR TICK CHECKBOXES) ---
cfg = load_json(CONFIG_FILE, {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
})

st.subheader("⚙️ Scanner Settings")
bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))
timeframe = st.selectbox("Timeframe", ["15m", "1h", "4h"], index=["15m", "1h", "4h"].index(cfg.get("timeframe", "15m")))
session_filter = st.checkbox("Active MYT Session Filter (3 PM - 11 PM, Mon-Fri)", value=cfg.get("session_filter", True))

st.write("**Active Pairs to Scan:**")
col1, col2, col3 = st.columns(3)
current_pairs = cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"])

with col1:
    tick_xau = st.checkbox("XAUUSD", value="XAUUSD" in current_pairs)
with col2:
    tick_eur = st.checkbox("EURUSD", value="EURUSD" in current_pairs)
with col3:
    tick_btc = st.checkbox("BTCUSD", value="BTCUSD" in current_pairs)

selected_pairs = []
if tick_xau:
    selected_pairs.append("XAUUSD")
if tick_eur:
    selected_pairs.append("EURUSD")
if tick_btc:
    selected_pairs.append("BTCUSD")

if st.button("💾 Save Settings", type="primary"):
    cfg["bot_active"] = bot_active
    cfg["timeframe"] = timeframe
    cfg["pairs"] = selected_pairs
    cfg["session_filter"] = session_filter
    save_json(CONFIG_FILE, cfg)
    st.success("Settings saved!")

st.divider()

# --- 2. WEEKLY PAIR SCOREBOARD (AUTO-TRACKED) ---
st.subheader("🏆 Weekly Pair Scoreboard")

default_stats = {
    "week_id": get_current_week_id(),
    "pairs": {p: {"wins": 0, "losses": 0, "active_trade": None} for p in PAIRS}
}
stats = load_json(STATS_FILE, default_stats)

m_cols = st.columns(3)
for idx, pair in enumerate(PAIRS):
    p_data = stats.get("pairs", {}).get(pair, {"wins": 0, "losses": 0})
    w, l = p_data.get("wins", 0), p_data.get("losses", 0)
    tot = w + l
    rate = round((w / tot) * 100) if tot > 0 else 0
    with m_cols[idx]:
        st.metric(label=pair, value=f"{w}W - {l}L", delta=f"{rate}% Win Rate")

st.caption("Click the copy icon in the top-right corner of the box below to copy the scoreboard:")
scoreboard_text = format_scoreboard_text(stats)
st.code(scoreboard_text, language=None)
