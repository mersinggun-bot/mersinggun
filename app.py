import os
import json
from datetime import datetime
import pytz
import streamlit as st

st.set_page_config(page_title="Mersinggun Control & Scoreboard", page_icon="📊", layout="centered")

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

ALL_PAIRS = [
    "XAUUSD", "BTCUSD",
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD",
    "GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"
]

GOLD_CRYPTO = ["XAUUSD", "BTCUSD"]
MAJOR_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
JPY_CROSSES = ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]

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

def load_weekly_stats():
    week_id = get_current_week_id()
    default_stats = {
        "week_id": week_id,
        "last_sent_week": "",
        "pairs": {p: {"wins": 0, "losses": 0, "active_trade": None} for p in ALL_PAIRS}
    }
    stats = load_json(STATS_FILE, default_stats)
    if stats.get("week_id") != week_id:
        stats = default_stats
    for p in ALL_PAIRS:
        if p not in stats["pairs"]:
            stats["pairs"][p] = {"wins": 0, "losses": 0, "active_trade": None}
    return stats

def format_scoreboard_text(stats, selected_pairs):
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    week_num = datetime.now(myt).isocalendar()[1]
    lines = [
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    display_pairs = selected_pairs if selected_pairs else ALL_PAIRS
    for pair in display_pairs:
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

cfg = load_json(CONFIG_FILE, {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
})

# Initialize checkbox session state once
for p in ALL_PAIRS:
    if f"chk_{p}" not in st.session_state:
        st.session_state[f"chk_{p}"] = p in cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"])

st.subheader("⚙️ Scanner Settings")
bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))
tf_options = ["15m", "1h", "4h"]
current_tf = cfg.get("timeframe", "15m")
timeframe = st.selectbox("Timeframe", tf_options, index=tf_options.index(current_tf) if current_tf in tf_options else 0)
session_filter = st.checkbox("Active MYT Session Filter (3 PM – 11 PM MYT)", value=cfg.get("session_filter", True))

# Select All / Deselect All Shortcut Buttons
col_all, col_none = st.columns(2)
with col_all:
    if st.button("✅ Select All (15 Pairs)", use_container_width=True):
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = True
        st.rerun()
with col_none:
    if st.button("⬜ Deselect All", use_container_width=True):
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = False
        st.rerun()

st.markdown("**Gold & Crypto**")
cols_gc = st.columns(3)
for idx, p in enumerate(GOLD_CRYPTO):
    with cols_gc[idx % 3]:
        st.checkbox(p, key=f"chk_{p}")

st.markdown("**Major Forex Pairs**")
cols_maj = st.columns(3)
for idx, p in enumerate(MAJOR_PAIRS):
    with cols_maj[idx % 3]:
        st.checkbox(p, key=f"chk_{p}")

st.markdown("**JPY Cross Pairs**")
cols_jpy = st.columns(3)
for idx, p in enumerate(JPY_CROSSES):
    with cols_jpy[idx % 3]:
        st.checkbox(p, key=f"chk_{p}")

selected_pairs = [p for p in ALL_PAIRS if st.session_state.get(f"chk_{p}", False)]

if st.button("💾 Save Settings", type="primary"):
    cfg["bot_active"] = bot_active
    cfg["timeframe"] = timeframe
    cfg["pairs"] = selected_pairs
    cfg["session_filter"] = session_filter
    save_json(CONFIG_FILE, cfg)
    st.success(f"Settings saved! Monitoring {len(selected_pairs)} pair(s).")

st.divider()

st.subheader("📊 Weekly Pair Scoreboard")
stats = load_weekly_stats()

display_pairs = selected_pairs if selected_pairs else ALL_PAIRS
for i in range(0, len(display_pairs), 3):
    row_pairs = display_pairs[i:i+3]
    cols = st.columns(3)
    for idx, p in enumerate(row_pairs):
        w = stats["pairs"][p]["wins"]
        l = stats["pairs"][p]["losses"]
        tot = w + l
        rate = round((w / tot) * 100) if tot > 0 else 0
        cols[idx].metric(label=p, value=f"{w}W - {l}L", delta=f"{rate}% Win Rate")

st.markdown("**Copy Scoreboard Text** *(click the copy icon in the top-right corner)*")
scoreboard_text = format_scoreboard_text(stats, selected_pairs)
st.code(scoreboard_text, language="text")
