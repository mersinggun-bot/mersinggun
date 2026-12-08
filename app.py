import os
import json
from datetime import datetime
import pytz
import streamlit as st

st.set_page_config(page_title="Mersinggun Bot Control", page_icon="🎯", layout="centered")

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

GOLD_PAIRS = ["XAUUSD"]
CRYPTO_PAIRS = ["BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"]
MAJOR_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
JPY_PAIRS = ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]
ALL_PAIRS = GOLD_PAIRS + CRYPTO_PAIRS + MAJOR_PAIRS + JPY_PAIRS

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
        "pairs": {p: {"wins": 0, "losses": 0, "active_trade": None} for p in ALL_PAIRS}
    }
    stats = load_json(STATS_FILE, default_stats)
    if stats.get("week_id") != week_id:
        stats = default_stats
    for p in ALL_PAIRS:
        if p not in stats["pairs"]:
            stats["pairs"][p] = {"wins": 0, "losses": 0, "active_trade": None}
    return stats

def build_scoreboard_text(stats):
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

st.title("🎯 Mersinggun Bot Control")

# --- 1. Scanner Settings & Pair Selection ---
cfg = load_json(CONFIG_FILE, {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
})

st.subheader("⚙️ Scanner Settings")
col_a, col_b, col_c = st.columns(3)
with col_a:
    bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))
with col_b:
    session_filter = st.toggle("MYT Session Filter", value=cfg.get("session_filter", True))
with col_c:
    tf_options = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    timeframe = st.selectbox("Timeframe", tf_options, index=tf_options.index(curr_tf) if curr_tf in tf_options else 0)

st.markdown("**Select Active Pairs to Scan:**")
btn_col1, btn_col2 = st.columns(2)
if btn_col1.button("✅ Select All (19 Pairs)", use_container_width=True):
    for p in ALL_PAIRS:
        st.session_state[f"chk_{p}"] = True
if btn_col2.button("❌ Deselect All", use_container_width=True):
    for p in ALL_PAIRS:
        st.session_state[f"chk_{p}"] = False

saved_pairs = set(cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"]))
selected_pairs = []

st.caption("Gold")
g_cols = st.columns(3)
for idx, p in enumerate(GOLD_PAIRS):
    if f"chk_{p}" not in st.session_state:
        st.session_state[f"chk_{p}"] = p in saved_pairs
    if g_cols[idx % 3].checkbox(p, key=f"chk_{p}"):
        selected_pairs.append(p)

st.caption("Major Crypto Pairs (24/7)")
c_cols = st.columns(3)
for idx, p in enumerate(CRYPTO_PAIRS):
    if f"chk_{p}" not in st.session_state:
        st.session_state[f"chk_{p}"] = p in saved_pairs
    if c_cols[idx % 3].checkbox(p, key=f"chk_{p}"):
        selected_pairs.append(p)

st.caption("Major Forex Pairs")
m_cols = st.columns(3)
for idx, p in enumerate(MAJOR_PAIRS):
    if f"chk_{p}" not in st.session_state:
        st.session_state[f"chk_{p}"] = p in saved_pairs
    if m_cols[idx % 3].checkbox(p, key=f"chk_{p}"):
        selected_pairs.append(p)

st.caption("JPY Cross Pairs")
j_cols = st.columns(3)
for idx, p in enumerate(JPY_PAIRS):
    if f"chk_{p}" not in st.session_state:
        st.session_state[f"chk_{p}"] = p in saved_pairs
    if j_cols[idx % 3].checkbox(p, key=f"chk_{p}"):
        selected_pairs.append(p)

if st.button("💾 Save Scanner Settings", type="primary", use_container_width=True):
    new_cfg = {
        "bot_active": bot_active,
        "timeframe": timeframe,
        "pairs": selected_pairs,
        "session_filter": session_filter
    }
    save_json(CONFIG_FILE, new_cfg)
    st.success(f"Saved! Active pairs ({len(selected_pairs)}): {', '.join(selected_pairs) if selected_pairs else 'None'}")

st.divider()

# --- 2. Automated Weekly Pair Scoreboard ---
st.subheader("📊 Weekly Pair Scoreboard (All 19 Pairs)")
stats = load_weekly_stats()

tot_w = sum(stats["pairs"][p]["wins"] for p in ALL_PAIRS)
tot_l = sum(stats["pairs"][p]["losses"] for p in ALL_PAIRS)
tot_all = tot_w + tot_l
overall_wr = round((tot_w / tot_all) * 100) if tot_all > 0 else 0

m1, m2, m3 = st.columns(3)
m1.metric("Total Wins", f"{tot_w}W")
m2.metric("Total Losses", f"{tot_l}L")
m3.metric("Overall Winrate", f"{overall_wr}%")

st.caption("Click the copy icon in the top-right corner of the box below to copy:")
scoreboard_text = build_scoreboard_text(stats)
st.code(scoreboard_text, language="markdown")
