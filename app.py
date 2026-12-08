import os
import json
import base64
import requests
import streamlit as st
from datetime import datetime
import pytz

st.set_page_config(page_title="Mersinggun Remote Control", page_icon="🎯", layout="wide")

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", os.environ.get("GITHUB_TOKEN", ""))
GITHUB_REPO = st.secrets.get("GITHUB_REPO", os.environ.get("GITHUB_REPO", "mersinggun-bot/mersinggun"))

GOLD_CRYPTO = ["XAUUSD", "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"]
MAJORS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
JPY_CROSSES = ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]
ALL_PAIRS = GOLD_CRYPTO + MAJORS + JPY_CROSSES

PAIR_STRATEGY = {
    "XAUUSD": "VIDYA",
    "BTCUSD": "VIDYA",
    "ETHUSD": "VIDYA",
    "USDJPY": "VIDYA",
    "GBPJPY": "VIDYA",
    "EURJPY": "VIDYA",
    "AUDJPY": "VIDYA",
    "SOLUSD": "Squeeze",
    "XRPUSD": "Squeeze",
    "BNBUSD": "Squeeze",
    "EURUSD": "Squeeze",
    "GBPUSD": "Squeeze",
    "USDCAD": "Squeeze",
    "USDCHF": "Squeeze",
    "AUDUSD": "Squeeze",
    "NZDUSD": "Squeeze",
    "CADJPY": "Squeeze",
    "CHFJPY": "Squeeze",
    "NZDJPY": "Squeeze",
}

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)

    if GITHUB_TOKEN:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{CONFIG_FILE}"
        headers = {
            "Authorization": f"Bearer {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json"
        }
        get_res = requests.get(url, headers=headers)
        sha = get_res.json().get("sha") if get_res.status_code == 200 else None
        content_b64 = base64.b64encode(json.dumps(cfg, indent=2).encode("utf-8")).decode("utf-8")
        payload = {
            "message": "Update bot_config.json via Streamlit Remote",
            "content": content_b64
        }
        if sha:
            payload["sha"] = sha
        put_res = requests.put(url, headers=headers, json=payload)
        if put_res.status_code in (200, 201):
            st.toast("Synced to GitHub!", icon="✅")
        else:
            st.warning(f"Saved locally, but GitHub sync returned {put_res.status_code}.")

def format_scoreboard_text(week_num, pairs_dict):
    lines = [
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in ALL_PAIRS:
        p_data = pairs_dict.get(pair, {"wins": 0, "losses": 0})
        w = p_data.get("wins", 0)
        l = p_data.get("losses", 0)
        tot = w + l
        rate = round((w / tot) * 100) if tot > 0 else 0
        tot_w += w
        tot_l += l
        strat = PAIR_STRATEGY.get(pair, "VIDYA")
        lines.append(f"• {pair} [{strat}]: {w}W - {l}L ({rate}%)")

    overall_tot = tot_w + tot_l
    overall_rate = round((tot_w / overall_tot) * 100) if overall_tot > 0 else 0
    lines.extend([
        "────────────────────",
        f"🏆 TOTAL: {tot_w}W - {tot_l}L ({overall_rate}%)"
    ])
    return chr(10).join(lines), tot_w, tot_l, overall_rate

st.title("🎯 Mersinggun Remote Control")

default_cfg = {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
}
cfg = load_json(CONFIG_FILE, default_cfg)
active_pairs = cfg.get("pairs", [])

myt = pytz.timezone("Asia/Kuala_Lumpur")
current_week_num = datetime.now(myt).isocalendar()[1]
default_stats = {
    "week_id": f"{datetime.now(myt).year}-W{current_week_num:02d}",
    "pairs": {p: {"wins": 0, "losses": 0, "active_trade": None} for p in ALL_PAIRS}
}
stats = load_json(STATS_FILE, default_stats)

# 3 Tabs with Weekly Scoreboard as the last (3rd) tab
tab_pairs, tab_settings, tab_scoreboard = st.tabs([
    "📊 Pair Selection",
    "⚙️ Bot Settings",
    "🏆 Weekly Scoreboard"
])

# ==========================================
# TAB 1: PAIR SELECTION
# ==========================================
with tab_pairs:
    st.subheader("Select Pairs to Scan")
    st.caption("Each pair runs its pre-assigned strategy automatically. Unticked pairs stay visible on the Weekly Scoreboard.")

    btn_col1, btn_col2, _ = st.columns([1.2, 1.2, 3])
    if btn_col1.button("✅ Select All (19 Pairs)", use_container_width=True):
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = True
    if btn_col2.button("❌ Deselect All", use_container_width=True):
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = False

    selected_pairs = []

    st.markdown("**Gold & Major Crypto (24/7)**")
    cols_gc = st.columns(3)
    for idx, p in enumerate(GOLD_CRYPTO):
        key = f"chk_{p}"
        if key not in st.session_state:
            st.session_state[key] = p in active_pairs
        if cols_gc[idx % 3].checkbox(f"{p} [{PAIR_STRATEGY[p]}]", key=key):
            selected_pairs.append(p)

    st.markdown("**Major Forex Pairs (Mon–Fri MYT)**")
    cols_maj = st.columns(4)
    for idx, p in enumerate(MAJORS):
        key = f"chk_{p}"
        if key not in st.session_state:
            st.session_state[key] = p in active_pairs
        if cols_maj[idx % 4].checkbox(f"{p} [{PAIR_STRATEGY[p]}]", key=key):
            selected_pairs.append(p)

    st.markdown("**JPY Cross Pairs (Mon–Fri MYT)**")
    cols_jpy = st.columns(3)
    for idx, p in enumerate(JPY_CROSSES):
        key = f"chk_{p}"
        if key not in st.session_state:
            st.session_state[key] = p in active_pairs
        if cols_jpy[idx % 3].checkbox(f"{p} [{PAIR_STRATEGY[p]}]", key=key):
            selected_pairs.append(p)

    st.divider()
    if st.button("💾 Save Selected Pairs", type="primary", use_container_width=True):
        cfg["pairs"] = selected_pairs
        save_config(cfg)
        st.success(f"Saved {len(selected_pairs)} active pairs!")

# ==========================================
# TAB 2: BOT SETTINGS
# ==========================================
with tab_settings:
    st.subheader("Scanner & Session Controls")

    bot_active = st.toggle("Bot Active (Master Switch)", value=cfg.get("bot_active", True))
    tf_options = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    tf_idx = tf_options.index(curr_tf) if curr_tf in tf_options else 0
    timeframe = st.selectbox("Chart Timeframe", tf_options, index=tf_idx)
    session_filter = st.toggle(
        "MYT Active Session Filter (Mon–Fri, 3:00 PM – 11:59 PM MYT)",
        value=cfg.get("session_filter", True)
    )

    st.divider()
    if st.button("💾 Save Bot Settings", type="primary", use_container_width=True):
        cfg["bot_active"] = bot_active
        cfg["timeframe"] = timeframe
        cfg["session_filter"] = session_filter
        save_config(cfg)
        st.success("Bot settings saved!")

# ==========================================
# TAB 3 (LAST PAGE): WEEKLY SCOREBOARD
# ==========================================
with tab_scoreboard:
    st.subheader("Weekly Win/Loss Scoreboard (All 19 Pairs)")

    has_last_week = bool(stats.get("last_week"))
    if has_last_week:
        view_choice = st.radio(
            "Select Week",
            ["This Week", "Last Week"],
            horizontal=True,
            label_visibility="collapsed"
        )
    else:
        view_choice = "This Week"

    if view_choice == "Last Week" and has_last_week:
        lw_data = stats["last_week"]
        lw_id = lw_data.get("week_id", "")
        display_week_num = int(lw_id.split("-W")[1]) if "-W" in lw_id else max(1, current_week_num - 1)
        display_pairs = lw_data.get("pairs", {})
    else:
        display_week_num = current_week_num
        display_pairs = stats.get("pairs", {})

    sb_text, tot_w, tot_l, overall_rate = format_scoreboard_text(display_week_num, display_pairs)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Wins", f"{tot_w}W")
    m2.metric("Total Losses", f"{tot_l}L")
    m3.metric("Overall Winrate", f"{overall_rate}%")
    open_trades = [
        f"{p} ({display_pairs[p]['active_trade']['direction']})"
        for p in ALL_PAIRS
        if display_pairs.get(p, {}).get("active_trade")
    ]
    m4.metric("Open Trades", len(open_trades))

    if open_trades and view_choice == "This Week":
        st.info("⏳ **Active Trades Waiting for TP1 / SL:** " + ", ".join(open_trades))

    st.caption("Click the copy icon in the top-right corner of the box below to copy the full 19-pair scoreboard:")
    st.code(sb_text, language="markdown")
