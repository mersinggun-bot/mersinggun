import os
import json
import base64
import requests
import streamlit as st
from datetime import datetime
import pytz

st.set_page_config(page_title="Mersinggun Remote Control", page_icon="🎯", layout="wide")

REPO_OWNER = "mersinggun-bot"
REPO_NAME = "mersinggun"
CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

GOLD_CRYPTO = ["XAUUSD", "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"]
MAJOR_PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"]
JPY_CROSSES = ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]
ALL_PAIRS = GOLD_CRYPTO + MAJOR_PAIRS + JPY_CROSSES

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
    "NZDJPY": "Squeeze"
}

PAIR_AUTO_TF = {
    "XAUUSD": "15m",
    "BTCUSD": "15m",
    "ETHUSD": "15m",
    "EURUSD": "15m",
    "GBPUSD": "15m",
    "USDJPY": "15m",
    "GBPJPY": "15m",
    "EURJPY": "15m",
    "SOLUSD": "1h",
    "XRPUSD": "1h",
    "BNBUSD": "1h",
    "USDCAD": "1h",
    "USDCHF": "1h",
    "AUDUSD": "1h",
    "NZDUSD": "1h",
    "AUDJPY": "1h",
    "CADJPY": "1h",
    "CHFJPY": "1h",
    "NZDJPY": "1h"
}

DEFAULT_SELECTED = [
    "XAUUSD", "BTCUSD", "ETHUSD",
    "EURUSD", "GBPUSD", "USDJPY",
    "GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"
]

def get_github_token():
    try:
        if "GITHUB_TOKEN" in st.secrets:
            return st.secrets["GITHUB_TOKEN"]
    except Exception:
        pass
    return os.environ.get("GITHUB_TOKEN", "")

def gh_load_json(filename, default):
    token = get_github_token()
    if token:
        url = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/contents/{filename}"
        headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json"
        }
        try:
            r = requests.get(url, headers=headers, timeout=10)
            if r.status_code == 200:
                data = r.json()
                content = base64.b64decode(data["content"]).decode("utf-8")
                return json.loads(content), data["sha"]
        except Exception:
            pass
    if os.path.exists(filename):
        with open(filename, "r") as f:
            return json.load(f), None
    return default, None

def gh_save_json(filename, payload, sha, commit_msg):
    with open(filename, "w") as f:
        json.dump(payload, f, indent=2)
    token = get_github_token()
    if not token:
        return False, "Saved locally only (GITHUB_TOKEN not found in Streamlit Secrets)."
    url = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/contents/{filename}"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    if not sha:
        r_get = requests.get(url, headers=headers, timeout=10)
        if r_get.status_code == 200:
            sha = r_get.json().get("sha")
    encoded = base64.b64encode(json.dumps(payload, indent=2).encode("utf-8")).decode("utf-8")
    body = {
        "message": commit_msg,
        "content": encoded
    }
    if sha:
        body["sha"] = sha
    r_put = requests.put(url, headers=headers, json=body, timeout=10)
    if r_put.status_code in (200, 201):
        return True, "Saved & synced directly to GitHub!"
    return False, f"GitHub API error ({r_put.status_code}): {r_put.text}"

def format_scoreboard_text(pairs_dict, title_label):
    nl = chr(10)
    lines = [
        f"📊 MERSINGGUN {title_label} SCOREBOARD",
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
        tf_tag = PAIR_AUTO_TF.get(pair, "15m")
        lines.append(f"• {pair} [{strat}|{tf_tag}]: {w}W - {l}L ({rate}%)")

    overall_tot = tot_w + tot_l
    overall_rate = round((tot_w / overall_tot) * 100) if overall_tot > 0 else 0
    lines.extend([
        "────────────────────",
        f"🏆 TOTAL: {tot_w}W - {tot_l}L ({overall_rate}%)"
    ])
    return nl.join(lines)

default_cfg = {
    "bot_active": True,
    "smart_auto_tf": True,
    "timeframe": "15m",
    "pairs": DEFAULT_SELECTED,
    "session_filter": True
}
cfg, cfg_sha = gh_load_json(CONFIG_FILE, default_cfg)

default_stats = {
    "week_id": "",
    "pairs": {p: {"wins": 0, "losses": 0, "active_trade": None} for p in ALL_PAIRS},
    "last_week": None
}
stats, _ = gh_load_json(STATS_FILE, default_stats)

st.title("🎯 Mersinggun Bot Remote Control")
if get_github_token():
    st.caption(f"🟢 Connected to GitHub (`{REPO_OWNER}/{REPO_NAME}`)")
else:
    st.caption("🟡 Local Mode — Add `GITHUB_TOKEN` in Streamlit Secrets to sync changes to GitHub.")

tab1, tab2, tab3 = st.tabs(["📊 Pair Selection", "⚙️ Bot Settings", "🏆 Weekly Scoreboard"])

# TAB 1: PAIR SELECTION (ALL 19 PAIRS)
with tab1:
    st.subheader("Select Active Trading Pairs (19 Pairs)")
    st.caption("Each pair automatically uses its pre-assigned strategy ([VIDYA] or [Squeeze]) and Smart Auto timeframe (15m or 1h).")

    saved_pairs = cfg.get("pairs", DEFAULT_SELECTED)
    for p in ALL_PAIRS:
        if f"chk_{p}" not in st.session_state:
            st.session_state[f"chk_{p}"] = (p in saved_pairs)

    bcol1, bcol2, _ = st.columns([1, 1, 2])
    with bcol1:
        if st.button("✅ Select All (19)", use_container_width=True):
            for p in ALL_PAIRS:
                st.session_state[f"chk_{p}"] = True
            st.rerun()
    with bcol2:
        if st.button("⬜ Deselect All", use_container_width=True):
            for p in ALL_PAIRS:
                st.session_state[f"chk_{p}"] = False
            st.rerun()

    st.markdown("**Gold & Crypto (24/7)**")
    cols_gc = st.columns(3)
    for idx, pair in enumerate(GOLD_CRYPTO):
        with cols_gc[idx % 3]:
            st.checkbox(f"{pair} [{PAIR_STRATEGY[pair]}] ({PAIR_AUTO_TF[pair]})", key=f"chk_{pair}")

    st.markdown("**Major Forex Pairs**")
    cols_mj = st.columns(3)
    for idx, pair in enumerate(MAJOR_PAIRS):
        with cols_mj[idx % 3]:
            st.checkbox(f"{pair} [{PAIR_STRATEGY[pair]}] ({PAIR_AUTO_TF[pair]})", key=f"chk_{pair}")

    st.markdown("**JPY Cross Pairs**")
    cols_jp = st.columns(3)
    for idx, pair in enumerate(JPY_CROSSES):
        with cols_jp[idx % 3]:
            st.checkbox(f"{pair} [{PAIR_STRATEGY[pair]}] ({PAIR_AUTO_TF[pair]})", key=f"chk_{pair}")

    selected_pairs = [p for p in ALL_PAIRS if st.session_state.get(f"chk_{p}", False)]
    st.info(f"Currently ticked: **{len(selected_pairs)} / {len(ALL_PAIRS)} pairs**")

    if st.button("💾 Save Selected Pairs to GitHub", type="primary"):
        cfg["pairs"] = selected_pairs
        ok, msg = gh_save_json(CONFIG_FILE, cfg, cfg_sha, "Update active pairs from remote app")
        if ok:
            st.success(msg)
        else:
            st.warning(msg)

# TAB 2: BOT SETTINGS
with tab2:
    st.subheader("Scanner Controls & Timeframe")

    bot_active = st.toggle("Bot Active (Master Switch)", value=cfg.get("bot_active", True))

    st.markdown("---")
    smart_auto = st.toggle(
        "Smart Auto Timeframe (15m + 1h)",
        value=cfg.get("smart_auto_tf", True),
        help="ON: Uses each pair's ideal timeframe automatically (15m for fast movers, 1h for altcoins & smoother Forex). OFF: Unlocks manual single-timeframe override for all pairs."
    )

    tf_options = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    if curr_tf not in tf_options:
        curr_tf = "15m"

    manual_tf = st.selectbox(
        "Manual Chart Timeframe (Applies to all pairs when Smart Auto is OFF)",
        options=tf_options,
        index=tf_options.index(curr_tf),
        disabled=smart_auto
    )

    if smart_auto:
        st.caption("🔒 Manual timeframe is locked while **Smart Auto Timeframe** is ON.")
    else:
        st.caption(f"🔓 Manual override active: all ticked pairs will scan on **{manual_tf}**.")

    st.markdown("---")
    session_filter = st.toggle(
        "MYT Session Filter (3:00 PM – 11:59 PM MYT for Gold & Forex)",
        value=cfg.get("session_filter", True)
    )

    if st.button("💾 Save Bot Settings to GitHub", type="primary"):
        cfg["bot_active"] = bot_active
        cfg["smart_auto_tf"] = smart_auto
        cfg["timeframe"] = manual_tf
        cfg["session_filter"] = session_filter
        ok, msg = gh_save_json(CONFIG_FILE, cfg, cfg_sha, "Update bot settings from remote app")
        if ok:
            st.success(msg)
        else:
            st.warning(msg)

# TAB 3: WEEKLY SCOREBOARD (LAST TAB)
with tab3:
    rcol1, rcol2 = st.columns([3, 1])
    with rcol1:
        st.subheader("Weekly Win / Loss Scoreboard (All 19 Pairs)")
    with rcol2:
        if st.button("🔄 Refresh Stats", use_container_width=True):
            st.rerun()

    view_choice = st.radio(
        "Select Week:",
        options=["This Week", "Last Week"],
        horizontal=True
    )

    myt = pytz.timezone("Asia/Kuala_Lumpur")
    curr_week_num = datetime.now(myt).isocalendar()[1]

    if view_choice == "This Week":
        active_pairs_stats = stats.get("pairs", {})
        week_label = f"WEEK {curr_week_num}"
    else:
        last_wk = stats.get("last_week")
        if last_wk and "pairs" in last_wk:
            active_pairs_stats = last_wk["pairs"]
            week_label = f"LAST WEEK ({last_wk.get('week_id', '')})"
        else:
            active_pairs_stats = {}
            week_label = "LAST WEEK (No Archived Data Yet)"

    total_w = sum(active_pairs_stats.get(p, {}).get("wins", 0) for p in ALL_PAIRS)
    total_l = sum(active_pairs_stats.get(p, {}).get("losses", 0) for p in ALL_PAIRS)
    total_trades = total_w + total_l
    overall_wr = round((total_w / total_trades) * 100) if total_trades > 0 else 0
    open_trades = [
        p for p in ALL_PAIRS
        if view_choice == "This Week" and active_pairs_stats.get(p, {}).get("active_trade")
    ]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Wins", f"{total_w}W")
    m2.metric("Total Losses", f"{total_l}L")
    m3.metric("Overall Winrate", f"{overall_wr}%")
    m4.metric("Open Trades", len(open_trades))

    if open_trades:
        st.info("⏳ **Active Trades Waiting for TP1 / SL:** " + ", ".join(open_trades))

    st.caption("Tap the **Copy** icon in the top-right corner of the box below:")
    sb_text = format_scoreboard_text(active_pairs_stats, week_label)
    st.code(sb_text, language="markdown")
