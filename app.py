import os
import json
import base64
import requests
import streamlit as st
from datetime import datetime
import pytz

st.set_page_config(page_title="Mersinggun Remote Control", page_icon="🎯", layout="centered")

CONFIG_FILE = "bot_config.json"
STATS_FILE = "weekly_stats.json"

ALL_PAIRS = {
    "Gold & Crypto (24/7)": [
        ("XAUUSD", "VIDYA"),
        ("BTCUSD", "VIDYA"),
        ("ETHUSD", "VIDYA"),
        ("SOLUSD", "Squeeze"),
        ("XRPUSD", "Squeeze"),
        ("BNBUSD", "Squeeze"),
    ],
    "Major Forex Pairs": [
        ("USDJPY", "VIDYA"),
        ("EURUSD", "Squeeze"),
        ("GBPUSD", "Squeeze"),
        ("USDCAD", "Squeeze"),
        ("USDCHF", "Squeeze"),
        ("AUDUSD", "Squeeze"),
        ("NZDUSD", "Squeeze"),
    ],
    "JPY Cross Pairs": [
        ("GBPJPY", "VIDYA"),
        ("EURJPY", "VIDYA"),
        ("AUDJPY", "VIDYA"),
        ("CADJPY", "Squeeze"),
        ("CHFJPY", "Squeeze"),
        ("NZDJPY", "Squeeze"),
    ]
}

FLAT_PAIRS = [p for group in ALL_PAIRS.values() for p, _ in group]

def load_json(path, default):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return default

def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)

    gh_token = st.secrets.get("GITHUB_TOKEN", os.environ.get("GITHUB_TOKEN", ""))
    gh_repo = st.secrets.get("GITHUB_REPO", os.environ.get("GITHUB_REPO", "mersinggun-bot/mersinggun"))
    if gh_token and gh_repo:
        url = f"https://api.github.com/repos/{gh_repo}/contents/{CONFIG_FILE}"
        headers = {
            "Authorization": f"token {gh_token}",
            "Accept": "application/vnd.github.v3+json"
        }
        r = requests.get(url, headers=headers)
        sha = r.json().get("sha") if r.status_code == 200 else None
        content_b64 = base64.b64encode(json.dumps(cfg, indent=2).encode("utf-8")).decode("utf-8")
        payload = {
            "message": "Update bot_config.json via Streamlit App",
            "content": content_b64
        }
        if sha:
            payload["sha"] = sha
        requests.put(url, headers=headers, json=payload)

def format_scoreboard_text(stats):
    myt = pytz.timezone("Asia/Kuala_Lumpur")
    week_num = datetime.now(myt).isocalendar()[1]
    nl = chr(10)
    lines = [
        f"📊 MERSINGGUN WEEK {week_num} SCOREBOARD",
        "────────────────────"
    ]
    tot_w, tot_l = 0, 0
    for pair in FLAT_PAIRS:
        p_data = stats.get("pairs", {}).get(pair, {"wins": 0, "losses": 0})
        w = p_data.get("wins", 0)
        l = p_data.get("losses", 0)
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
    return nl.join(lines)

st.title("🎯 Mersinggun Remote Control")

default_cfg = {
    "bot_active": True,
    "timeframe": "15m",
    "pairs": ["XAUUSD", "EURUSD", "BTCUSD"],
    "session_filter": True
}
cfg = load_json(CONFIG_FILE, default_cfg)
stats = load_json(STATS_FILE, {"pairs": {}})

# 1. Weekly Pair Scoreboard + Copy Button
st.subheader("📊 Weekly Pair Scoreboard (All 19 Pairs)")
scoreboard_text = format_scoreboard_text(stats)
st.caption("Click the copy icon in the top-right corner of the box below to copy:")
st.code(scoreboard_text, language="markdown")

st.divider()

# 2. Scanner Controls
st.subheader("⚙️ Scanner Settings")
bot_active = st.toggle("Bot Active", value=cfg.get("bot_active", True))

tf_options = ["15m", "1h", "4h"]
curr_tf = cfg.get("timeframe", "15m")
tf_index = tf_options.index(curr_tf) if curr_tf in tf_options else 0
timeframe = st.selectbox("Timeframe", tf_options, index=tf_index)

session_filter = st.checkbox(
    "Active Session Filter (Mon-Fri, 3:00 PM - 11:59 PM MYT for Forex/Gold)",
    value=cfg.get("session_filter", True)
)

st.divider()

# 3. Pair Selection Checkboxes
st.subheader("📈 Active Pairs & Auto-Routed Strategies")
col1, col2 = st.columns(2)
if col1.button("✅ Select All (19 Pairs)", use_container_width=True):
    for p in FLAT_PAIRS:
        st.session_state[f"chk_{p}"] = True
if col2.button("❌ Deselect All", use_container_width=True):
    for p in FLAT_PAIRS:
        st.session_state[f"chk_{p}"] = False

saved_pairs = set(cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"]))
selected_pairs = []

for group_name, pair_list in ALL_PAIRS.items():
    st.markdown(f"**{group_name}**")
    cols = st.columns(3)
    for idx, (pair, strat) in enumerate(pair_list):
        key = f"chk_{pair}"
        if key not in st.session_state:
            st.session_state[key] = pair in saved_pairs
        checked = cols[idx % 3].checkbox(f"{pair} [{strat}]", key=key)
        if checked:
            selected_pairs.append(pair)

st.divider()

if st.button("💾 Save Settings", type="primary", use_container_width=True):
    new_cfg = {
        "bot_active": bot_active,
        "timeframe": timeframe,
        "pairs": selected_pairs,
        "session_filter": session_filter
    }
    save_config(new_cfg)
    st.success(f"Settings saved! ({len(selected_pairs)} pairs active)")
