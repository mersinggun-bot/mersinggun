import os
import json
from datetime import datetime
import pytz
import streamlit as st

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

GOLD_PAIRS = ["XAUUSD"]
CRYPTO_PAIRS = ["BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"]
MAJOR_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
JPY_PAIRS = ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]

ALL_PAIRS = GOLD_PAIRS + CRYPTO_PAIRS + MAJOR_PAIRS + JPY_PAIRS

VIDYA_PAIRS = {"XAUUSD", "BTCUSD", "ETHUSD", "USDJPY", "GBPJPY", "EURJPY", "AUDJPY"}
SQUEEZE_PAIRS = {
    "SOLUSD", "XRPUSD", "BNBUSD",
    "EURUSD", "GBPUSD", "USDCAD", "USDCHF", "AUDUSD", "NZDUSD",
    "CADJPY", "CHFJPY", "NZDJPY"
}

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
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD (ALL 19 PAIRS)",
        "────────────────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in ALL_PAIRS:
        p_data = stats["pairs"].get(pair, {"wins": 0, "losses": 0})
        w, l = p_data["wins"], p_data["losses"]
        tot = w + l
        rate = round((w / tot) * 100) if tot > 0 else 0
        tot_w += w
        tot_l += l
        tag = "SQZ" if pair in SQUEEZE_PAIRS else "VID"
        lines.append(f"• {pair} [{tag}]: {w}W - {l}L ({rate}%)")

    overall_tot = tot_w + tot_l
    overall_rate = round((tot_w / overall_tot) * 100) if overall_tot > 0 else 0
    lines.extend([
        "────────────────────────────────",
        f"🏆 TOTAL WINRATE: {tot_w}W - {tot_l}L ({overall_rate}%)"
    ])
    return "
".join(lines)

def format_checkbox_label(pair):
    strat = "Squeeze" if pair in SQUEEZE_PAIRS else "VIDYA"
    return f"{pair} [{strat}]"

st.set_page_config(page_title="Mersinggun Control & Scoreboard", page_icon="📊", layout="centered")
st.title("🎯 Mersinggun Bot Control")

# --- 1. BOT CONFIGURATION & PAIR CHECKBOXES ---
cfg = load_json(CONFIG_FILE, {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "BTCUSD", "ETHUSD"],
    "session_filter": True
})

st.subheader("⚙️ Scanner Settings & Active Pairs")
st.caption("Each pair automatically uses its pre-assigned strategy: **[VIDYA]** = Volumatic VIDYA Breakout | **[Squeeze]** = Bollinger Squeeze + 50 EMA")

col_top1, col_top2, col_top3 = st.columns(3)
with col_top1:
    bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))
with col_top2:
    tf_options = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    tf_idx = tf_options.index(curr_tf) if curr_tf in tf_options else 0
    timeframe = st.selectbox("Timeframe", tf_options, index=tf_idx)
with col_top3:
    session_filter = st.toggle("MYT Session Filter", value=cfg.get("session_filter", True))

if "selected_pairs" not in st.session_state:
    st.session_state.selected_pairs = set(cfg.get("pairs", ["XAUUSD", "BTCUSD", "ETHUSD"]))

btn_col1, btn_col2 = st.columns(2)
with btn_col1:
    if st.button("✅ Select All (19 Pairs)", use_container_width=True):
        st.session_state.selected_pairs = set(ALL_PAIRS)
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = True
        st.rerun()
with btn_col2:
    if st.button("⬜ Deselect All", use_container_width=True):
        st.session_state.selected_pairs = set()
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = False
        st.rerun()

def render_pair_group(title, pair_list, cols_count=3):
    st.markdown(f"**{title}**")
    cols = st.columns(cols_count)
    selected = []
    for idx, pair in enumerate(pair_list):
        with cols[idx % cols_count]:
            default_val = pair in st.session_state.selected_pairs
            if st.checkbox(format_checkbox_label(pair), value=default_val, key=f"chk_{pair}"):
                selected.append(pair)
    return selected

sel_gold = render_pair_group("🥇 Gold", GOLD_PAIRS, cols_count=3)
sel_crypto = render_pair_group("₿ Major Crypto Pairs (24/7)", CRYPTO_PAIRS, cols_count=3)
sel_majors = render_pair_group("💱 Major Forex Pairs", MAJOR_PAIRS, cols_count=3)
sel_jpy = render_pair_group("💴 JPY Cross Pairs", JPY_PAIRS, cols_count=3)

updated_pairs = sel_gold + sel_crypto + sel_majors + sel_jpy
st.session_state.selected_pairs = set(updated_pairs)

if st.button("💾 Save Scanner Settings", type="primary", use_container_width=True):
    cfg["bot_active"] = bot_active
    cfg["timeframe"] = timeframe
    cfg["pairs"] = updated_pairs
    cfg["session_filter"] = session_filter
    save_json(CONFIG_FILE, cfg)
    st.success(f"Saved! Monitoring {len(updated_pairs)} pair(s) on {timeframe}.")

st.divider()

# --- 2. AUTOMATED WEEKLY PAIR SCOREBOARD (ALL 19 PAIRS) ---
stats = load_weekly_stats()
st.subheader(f"🏆 Weekly Pair Winrate ({stats['week_id']})")
st.caption("Displays live weekly winrates for all 19 pairs automatically (resets every Monday MYT).")

tot_w = sum(stats["pairs"][p]["wins"] for p in ALL_PAIRS)
tot_l = sum(stats["pairs"][p]["losses"] for p in ALL_PAIRS)
tot_trades = tot_w + tot_l
tot_rate = round((tot_w / tot_trades) * 100) if tot_trades > 0 else 0

m1, m2, m3 = st.columns(3)
m1.metric("Total Wins", f"{tot_w}W")
m2.metric("Total Losses", f"{tot_l}L")
m3.metric("Overall Winrate", f"{tot_rate}%")

st.markdown("**📋 Copy Text Scoreboard (Click the Copy icon in the top-right corner of the box):**")
scoreboard_str = build_scoreboard_text(stats)
st.code(scoreboard_str, language="markdown")
