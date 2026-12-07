import os
import json
from datetime import datetime
import pytz
import streamlit as st

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"
TV_PAIRS = ["XAUUSD", "EURUSD", "BTCUSD"]

st.set_page_config(page_title="Mersinggun Control & Scoreboard", page_icon="📊")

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

def get_stats():
    week_id = get_current_week_id()
    default_stats = {
        "week_id": week_id,
        "last_sent_week": "",
        "pairs": {p: {"wins": 0, "losses": 0, "active_trade": None} for p in TV_PAIRS}
    }
    stats = load_json(STATS_FILE, default_stats)
    if stats.get("week_id") != week_id:
        stats = default_stats
    for p in TV_PAIRS:
        if p not in stats["pairs"]:
            stats["pairs"][p] = {"wins": 0, "losses": 0, "active_trade": None}
    return stats

def format_scoreboard_text(stats):
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    week_num = datetime.now(myt).isocalendar()[1]
    lines = [
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in TV_PAIRS:
        p_data = stats["pairs"].get(pair, {"wins": 0, "losses": 0})
        w, l = p_data["wins"], p_data["losses"]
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

st.title("🎯 Mersinggun Bot Control")

# --- Bot Remote Control ---
cfg = load_json(CONFIG_FILE, {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": TV_PAIRS,
    "session_filter": True
})

with st.expander("⚙️ Scanner Settings", expanded=False):
    bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))
    timeframe = st.selectbox("Timeframe", ["15m", "1h", "4h"], index=["15m", "1h", "4h"].index(cfg.get("timeframe", "15m")))
    selected_pairs = st.multiselect("Active Pairs", TV_PAIRS, default=cfg.get("pairs", TV_PAIRS))
    session_filter = st.toggle("MYT Session Filter (3 PM - 11 PM)", value=cfg.get("session_filter", True))

    if st.button("Save Settings"):
        save_json(CONFIG_FILE, {
            "bot_active": bot_active,
            "timeframe": timeframe,
            "pairs": selected_pairs,
            "session_filter": session_filter
        })
        st.success("Settings saved to bot_config.json!")

# --- Weekly Scoreboard ---
st.divider()
st.subheader("🏆 Weekly Pair Scoreboard")

stats = get_stats()
cols = st.columns(len(TV_PAIRS))

for idx, pair in enumerate(TV_PAIRS):
    p_data = stats["pairs"][pair]
    w, l = p_data["wins"], p_data["losses"]
    tot = w + l
    rate = round((w / tot) * 100) if tot > 0 else 0
    with cols[idx]:
        st.metric(label=pair, value=f"{w}W - {l}L", delta=f"{rate}% Win Rate")

st.markdown("**Copy Scoreboard Text** *(click the copy icon in the top-right of the box below)*:")
scoreboard_text = format_scoreboard_text(stats)
st.code(scoreboard_text, language="text")

# --- Manual Adjustment / Reset ---
with st.expander("🛠️ Manual W/L Adjustment"):
    adj_pair = st.selectbox("Select Pair", TV_PAIRS)
    c1, c2, c3 = st.columns(3)
    if c1.button("+1 Win"):
        stats["pairs"][adj_pair]["wins"] += 1
        save_json(STATS_FILE, stats)
        st.rerun()
    if c2.button("+1 Loss"):
        stats["pairs"][adj_pair]["losses"] += 1
        save_json(STATS_FILE, stats)
        st.rerun()
    if c3.button("Reset Pair"):
        stats["pairs"][adj_pair] = {"wins": 0, "losses": 0, "active_trade": None}
        save_json(STATS_FILE, stats)
        st.rerun()
