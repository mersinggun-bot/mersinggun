import os
import json
from datetime import datetime
import pytz
import streamlit as st

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

GOLD_CRYPTO = ["XAUUSD", "BTCUSD"]
MAJOR_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
JPY_CROSSES = ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]
ALL_PAIRS = GOLD_CRYPTO + MAJOR_PAIRS + JPY_CROSSES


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


def get_weekly_stats():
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
        if p not in stats.get("pairs", {}):
            stats.setdefault("pairs", {})[p] = {"wins": 0, "losses": 0, "active_trade": None}
    return stats


def format_scoreboard_text(stats):
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    week_num = datetime.now(myt).isocalendar()[1]
    lines = [
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in ALL_PAIRS:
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


st.set_page_config(page_title="Mersinggun Control & Scoreboard", page_icon="📊", layout="centered")
st.title("📡 Mersinggun Bot Control")

cfg = load_json(CONFIG_FILE, {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
})

# --- Bot Controls ---
st.subheader("⚙️ Scanner Settings")
col1, col2 = st.columns(2)
with col1:
    bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))
    session_filter = st.toggle("MYT Session Filter (3PM–11PM)", value=cfg.get("session_filter", True))
with col2:
    tf_options = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    timeframe = st.selectbox("Timeframe", tf_options, index=tf_options.index(curr_tf) if curr_tf in tf_options else 0)

st.markdown("**Select Active Pairs to Scan:**")
b_col1, b_col2 = st.columns(2)
if b_col1.button("✅ Select All (15 Pairs)", use_container_width=True):
    for p in ALL_PAIRS:
        st.session_state[f"chk_{p}"] = True
if b_col2.button("❌ Deselect All", use_container_width=True):
    for p in ALL_PAIRS:
        st.session_state[f"chk_{p}"] = False

saved_pairs = set(cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"]))
selected_pairs = []

st.caption("Gold & Crypto")
gc_cols = st.columns(3)
for idx, p in enumerate(GOLD_CRYPTO):
    default_val = st.session_state.get(f"chk_{p}", p in saved_pairs)
    if gc_cols[idx % 3].checkbox(p, value=default_val, key=f"chk_{p}"):
        selected_pairs.append(p)

st.caption("Major Forex Pairs")
maj_cols = st.columns(3)
for idx, p in enumerate(MAJOR_PAIRS):
    default_val = st.session_state.get(f"chk_{p}", p in saved_pairs)
    if maj_cols[idx % 3].checkbox(p, value=default_val, key=f"chk_{p}"):
        selected_pairs.append(p)

st.caption("JPY Cross Pairs")
jpy_cols = st.columns(3)
for idx, p in enumerate(JPY_CROSSES):
    default_val = st.session_state.get(f"chk_{p}", p in saved_pairs)
    if jpy_cols[idx % 3].checkbox(p, value=default_val, key=f"chk_{p}"):
        selected_pairs.append(p)

if st.button("💾 Save Settings", type="primary", use_container_width=True):
    cfg["bot_active"] = bot_active
    cfg["timeframe"] = timeframe
    cfg["pairs"] = selected_pairs
    cfg["session_filter"] = session_filter
    save_json(CONFIG_FILE, cfg)
    st.success("Settings saved to bot_config.json!")

st.divider()

# --- Weekly Scoreboard ---
st.subheader("🏆 Weekly Pair Scoreboard (All 15 Pairs)")
stats = get_weekly_stats()
scoreboard_text = format_scoreboard_text(stats)

# Built-in copy button in the top-right corner of the code block
st.code(scoreboard_text, language="text")
