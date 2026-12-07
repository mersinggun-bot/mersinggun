import streamlit as st
import requests
import base64
import json

st.set_page_config(page_title="Mersinggun Remote", page_icon="🎯", layout="centered")
st.title("🎯 Mersinggun Remote")
st.caption("Control your 15-Minute Telegram Auto-Scanner from anywhere")

GH_USER = "mersinggun-bot"
GH_REPO = "mersinggun"
GH_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
API_BASE = "https://" + "api." + "github.com" + f"/repos/{GH_USER}/{GH_REPO}"

HEADERS = {
    "Authorization": f"token {GH_TOKEN}",
    "Accept": "application/vnd.github.v3+json"
}

def read_github_file(filename):
    url = f"{API_BASE}/contents/{filename}"
    r = requests.get(url, headers=HEADERS)
    if r.status_code == 200:
        data = r.json()
        content = json.loads(base64.b64decode(data["content"]).decode("utf-8"))
        return content, data["sha"]
    return None, None

def update_github_file(filename, new_data, sha, commit_msg):
    url = f"{API_BASE}/contents/{filename}"
    encoded = base64.b64encode(json.dumps(new_data, indent=2).encode("utf-8")).decode("utf-8")
    payload = {"message": commit_msg, "content": encoded, "sha": sha}
    r = requests.put(url, headers=HEADERS, json=payload)
    return r.status_code == 200

def trigger_now():
    url = f"{API_BASE}/actions/workflows/scanner.yml/dispatches"
    r = requests.post(url, headers=HEADERS, json={"ref": "main"})
    return r.status_code == 204

if not GH_TOKEN:
    st.error("⚠️ Add `GITHUB_TOKEN` in Streamlit Secrets to unlock remote control.")
    st.stop()

cfg, cfg_sha = read_github_file("bot_config.json")
state, state_sha = read_github_file("last_alerts.json")

if cfg is None:
    st.error("Could not load bot_config.json. Check your GITHUB_TOKEN or repo name.")
    st.stop()

# 1. Master Power & Schedule
st.subheader("⚙️ Live Bot Controls")
bot_active = st.toggle("🟢 Auto-Scanner ON / OFF (Pause during big news)", value=cfg.get("bot_active", True))

col1, col2 = st.columns(2)
with col1:
    tf_options = ["15m", "1h", "4h"]
    curr_tf = cfg.get("timeframe", "15m")
    timeframe = st.selectbox("Scan Timeframe", tf_options, index=tf_options.index(curr_tf) if curr_tf in tf_options else 0)
with col2:
    session_filter = st.checkbox("MYT Session Filter (3PM–12AM only)", value=cfg.get("session_filter", True))

# 2. Individual Pair Toggles (1-Tap Per Pair)
st.markdown("**📊 Active Pairs (Tap to Toggle)**")
saved_pairs = cfg.get("pairs", ["XAUUSD", "EURUSD", "BTCUSD"])

p1, p2, p3 = st.columns(3)
with p1:
    on_xau = st.toggle("XAUUSD", value=("XAUUSD" in saved_pairs))
with p2:
    on_eur = st.toggle("EURUSD", value=("EURUSD" in saved_pairs))
with p3:
    on_btc = st.toggle("BTCUSD", value=("BTCUSD" in saved_pairs))

active_pairs = []
if on_xau:
    active_pairs.append("XAUUSD")
if on_eur:
    active_pairs.append("EURUSD")
if on_btc:
    active_pairs.append("BTCUSD")

if st.button("💾 Save Settings to Bot", use_container_width=True, type="primary"):
    new_cfg = {
        "bot_active": bot_active,
        "timeframe": timeframe,
        "pairs": active_pairs,
        "session_filter": session_filter
    }
    if update_github_file("bot_config.json", new_cfg, cfg_sha, "Update bot settings from phone"):
        st.success("✅ Saved! Your background bot will use these settings on its next scan.")
    else:
        st.error("❌ Failed to save settings. Check GITHUB_TOKEN.")

st.divider()

# 3. Live Alert Memory & Manual Triggers
st.subheader("📡 Current Alert Memory")
if state:
    cols = st.columns(len(state))
    for idx, (p, s) in enumerate(state.items()):
        cols[idx].metric(p, s)
else:
    st.info("No active alerts recorded yet.")

c1, c2 = st.columns(2)
with c1:
    if st.button("⚡ Scan Now (Force Run)", use_container_width=True):
        if trigger_now():
            st.success("🚀 Scan triggered! Check Telegram in ~25 seconds.")
        else:
            st.error("❌ Could not trigger scan.")
with c2:
    if st.button("🔄 Reset Alert Memory", use_container_width=True):
        if state_sha and update_github_file("last_alerts.json", {}, state_sha, "Reset alert memory"):
            st.success("🧹 Memory cleared! Bot can re-alert active setups.")
        else:
            st.info("Memory is already clean.")
