import os
import json
import base64
import requests
import streamlit as st
from datetime import datetime
import pytz

st.set_page_config(page_title="Mersinggun Remote Control", page_icon="🔫", layout="centered")

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

GITHUB_REPO = "mersinggun-bot/mersinggun"
GITHUB_BRANCH = "main"

def get_github_token():
    try:
        if "GITHUB_TOKEN" in st.secrets:
            return st.secrets["GITHUB_TOKEN"]
    except Exception:
        pass
    return os.environ.get("GITHUB_TOKEN", "")

def github_read_json(path, default):
    token = get_github_token()
    if token:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}?ref={GITHUB_BRANCH}"
        headers = {
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json"
        }
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                content = base64.b64decode(resp.json()["content"]).decode("utf-8")
                return json.loads(content)
        except Exception:
            pass
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return default

def github_write_json(path, data, commit_msg):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

    token = get_github_token()
    if not token:
        return False, "Saved locally only (GITHUB_TOKEN not found in Streamlit Secrets)."

    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{path}"
    headers = {
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github.v3+json"
    }
    sha = None
    try:
        get_resp = requests.get(f"{url}?ref={GITHUB_BRANCH}", headers=headers, timeout=10)
        if get_resp.status_code == 200:
            sha = get_resp.json().get("sha")
    except Exception:
        pass

    encoded_content = base64.b64encode(json.dumps(data, indent=2).encode("utf-8")).decode("utf-8")
    payload = {
        "message": commit_msg,
        "content": encoded_content,
        "branch": GITHUB_BRANCH
    }
    if sha:
        payload["sha"] = sha

    try:
        put_resp = requests.put(url, headers=headers, json=payload, timeout=10)
        if put_resp.status_code in (200, 201):
            return True, "Synced directly to GitHub!"
        return False, f"GitHub API error ({put_resp.status_code}): {put_resp.json().get('message', '')}"
    except Exception as e:
        return False, f"Connection error: {e}"

ALL_PAIRS = [
    "XAUUSD", "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD",
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD",
    "GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"
]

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

GROUPS = {
    "Gold & Crypto (24/7)": ["XAUUSD", "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD", "BNBUSD"],
    "Major Forex Pairs": ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "USDCAD", "NZDUSD"],
    "JPY Cross Pairs": ["GBPJPY", "EURJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"]
}

def format_scoreboard_text(pairs_dict, title_label):
    nl = chr(10)
    lines = [
        f"📊 MERSINGGUN {title_label} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in ALL_PAIRS:
        p_data = pairs_dict.get(pair, {"wins": 0, "losses": 0})
        w, l = p_data.get("wins", 0), p_data.get("losses", 0)
        tot = w + l
        rate = round((w / tot) * 100) if tot > 0 else 0
        tot_w += w
        tot_l += l
        lines.append(f"• {pair} [{PAIR_STRATEGY[pair]}]: {w}W - {l}L ({rate}%)")

    overall_tot = tot_w + tot_l
    overall_rate = round((tot_w / overall_tot) * 100) if overall_tot > 0 else 0
    lines.extend([
        "────────────────────",
        f"🏆 TOTAL: {tot_w}W - {tot_l}L ({overall_rate}%)"
    ])
    return nl.join(lines)

st.title("🔫 Mersinggun Remote Control")

if get_github_token():
    st.caption("🟢 Connected to GitHub (`mersinggun-bot/mersinggun`)")
else:
    st.warning("🟡 Offline Mode: Add `GITHUB_TOKEN` in Streamlit Secrets to sync changes to GitHub.")

default_cfg = {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
}
cfg = github_read_json(CONFIG_FILE, default_cfg)
stats = github_read_json(STATS_FILE, {"pairs": {}, "last_week": None})

tab_pairs, tab_settings, tab_scoreboard = st.tabs([
    "📊 Pair Selection",
    "⚙️ Bot Settings",
    "🏆 Weekly Scoreboard"
])

# TAB 1: PAIR SELECTION
with tab_pairs:
    st.subheader("Select Active Trading Pairs")
    st.caption("Tick the pairs you want the bot to scan. Each pair runs its pre-assigned strategy automatically.")

    col_all, col_none = st.columns(2)
    if col_all.button("✅ Select All (19 Pairs)", use_container_width=True):
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = True
    if col_none.button("⬜ Deselect All", use_container_width=True):
        for p in ALL_PAIRS:
            st.session_state[f"chk_{p}"] = False

    selected_pairs = []
    for group_name, group_pairs in GROUPS.items():
        st.markdown(f"**{group_name}**")
        cols = st.columns(3)
        for idx, pair in enumerate(group_pairs):
            key = f"chk_{pair}"
            if key not in st.session_state:
                st.session_state[key] = pair in cfg.get("pairs", [])
            label = f"{pair} [{PAIR_STRATEGY[pair]}]"
            if cols[idx % 3].checkbox(label, key=key):
                selected_pairs.append(pair)

    st.divider()
    if st.button("💾 Save Selected Pairs to GitHub", type="primary", use_container_width=True):
        cfg["pairs"] = selected_pairs
        ok, msg = github_write_json(CONFIG_FILE, cfg, f"Update active pairs ({len(selected_pairs)} selected)")
        if ok:
            st.success(f"✅ Saved {len(selected_pairs)} pairs! {msg}")
        else:
            st.warning(msg)

# TAB 2: BOT SETTINGS
with tab_settings:
    st.subheader("Scanner & Session Controls")

    bot_active = st.toggle("Bot Active (Master Switch)", value=cfg.get("bot_active", True))
    timeframes = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    tf_idx = timeframes.index(curr_tf) if curr_tf in timeframes else 0
    timeframe = st.selectbox("Chart Timeframe", timeframes, index=tf_idx)
    session_filter = st.toggle(
        "MYT Session Filter (Mon–Fri 3:00 PM – 11:59 PM for Gold & Forex)",
        value=cfg.get("session_filter", True)
    )

    st.divider()
    if st.button("💾 Save Bot Settings to GitHub", type="primary", use_container_width=True):
        cfg["bot_active"] = bot_active
        cfg["timeframe"] = timeframe
        cfg["session_filter"] = session_filter
        ok, msg = github_write_json(CONFIG_FILE, cfg, "Update bot settings via Remote App")
        if ok:
            st.success(f"✅ Settings updated! {msg}")
        else:
            st.warning(msg)

# TAB 3: WEEKLY SCOREBOARD (LAST PAGE)
with tab_scoreboard:
    st.subheader("Weekly Win/Loss Scoreboard")

    col_ref, _ = st.columns([1, 2])
    if col_ref.button("🔄 Refresh Stats", use_container_width=True):
        st.rerun()

    view_choice = st.radio(
        "Select Week View",
        ["This Week", "Last Week"],
        horizontal=True
    )

    myt = pytz.timezone("Asia/Kuala_Lumpur")
    curr_week_num = datetime.now(myt).isocalendar()[1]

    if view_choice == "This Week":
        pairs_data = stats.get("pairs", {})
        week_label = f"WEEK {curr_week_num}"
    else:
        last_wk = stats.get("last_week")
        if last_wk and isinstance(last_wk, dict):
            pairs_data = last_wk.get("pairs", {})
            week_label = last_wk.get("week_id", "LAST WEEK")
        else:
            pairs_data = {}
            week_label = "LAST WEEK (No Archived Data Yet)"

    tot_w = sum(pairs_data.get(p, {}).get("wins", 0) for p in ALL_PAIRS)
    tot_l = sum(pairs_data.get(p, {}).get("losses", 0) for p in ALL_PAIRS)
    tot_trades = tot_w + tot_l
    overall_wr = round((tot_w / tot_trades) * 100) if tot_trades > 0 else 0
    open_trades = [
        f"{p} ({pairs_data[p]['active_trade']['direction']})"
        for p in ALL_PAIRS
        if isinstance(pairs_data.get(p, {}).get("active_trade"), dict)
    ]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Wins", tot_w)
    m2.metric("Losses", tot_l)
    m3.metric("Winrate", f"{overall_wr}%")
    m4.metric("Open", len(open_trades))

    if view_choice == "This Week" and open_trades:
        st.info("⏳ Active Trades Waiting for TP1/SL: " + ", ".join(open_trades))

    st.caption("Click the copy icon in the top-right corner of the box below to copy:")
    sb_text = format_scoreboard_text(pairs_data, week_label)
    st.code(sb_text, language="markdown")
