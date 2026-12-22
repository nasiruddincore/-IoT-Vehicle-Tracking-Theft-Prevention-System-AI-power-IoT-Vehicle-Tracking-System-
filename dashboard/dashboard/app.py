import os
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

CSV_PATH = os.path.join(BASE_DIR, "data", "vehicle_telemetry.csv")
CMD_PATH = os.path.join(BASE_DIR, "data", "vehicle_commands.txt")
OUT_DIR = os.path.join(BASE_DIR, "outputs")

st.set_page_config(page_title="IoT Vehicle Tracking", page_icon="🚗", layout="wide")
st.title("IoT Vehicle Tracking & Theft Prevention Command Center")


def get_command() -> str:
    if os.path.exists(CMD_PATH):
        with open(CMD_PATH, "r", encoding="utf-8") as f:
            val = f.read().strip().upper()
            if val in {"LOCKED", "UNLOCKED"}:
                return val
    return "UNLOCKED"


def set_command(cmd: str) -> None:
    os.makedirs(os.path.dirname(CMD_PATH), exist_ok=True)
    with open(CMD_PATH, "w", encoding="utf-8") as f:
        f.write(cmd)


current_cmd = get_command()
st.sidebar.header("Security Control")
st.sidebar.write(f"Engine State: **{current_cmd}**")

if current_cmd == "UNLOCKED":
    if st.sidebar.button("Emergency Lock Engine", type="primary"):
        set_command("LOCKED")
        st.rerun()
else:
    if st.sidebar.button("Unlock Engine"):
        set_command("UNLOCKED")
        st.rerun()

if st.sidebar.button("Refresh Now"):
    st.rerun()

if not os.path.exists(CSV_PATH) or os.path.getsize(CSV_PATH) == 0:
    st.info("Run `python python_simulation/gps_tracker_sim.py` to generate telemetry rows.")
    st.stop()

df = pd.read_csv(CSV_PATH)
if df.empty:
    st.warning("Telemetry CSV has no rows yet.")
    st.stop()

if st.sidebar.button("Export Summary CSV"):
    os.makedirs(OUT_DIR, exist_ok=True)
    export_path = os.path.join(OUT_DIR, "telemetry_snapshot.csv")
    df.tail(500).to_csv(export_path, index=False)
    st.sidebar.success(f"Saved {export_path}")

latest = df.iloc[-1]
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Device", str(latest["device_id"]))
c2.metric("Speed", f"{latest['speed_kmh']} km/h")
c3.metric("Fuel", f"{latest['fuel_level']}%")
c4.metric("Engine", str(latest["engine_state"]))
c5.metric("Alert", str(latest["theft_alert"]))

if str(latest["theft_alert"]) != "OK":
    st.error(f"Active Alert: {latest['theft_alert']} ({latest['distance_m']} m from home)")

st.markdown(f"[Open Latest Coordinates in Google Maps]({latest['maps_url']})")

left, right = st.columns(2)
with left:
    st.subheader("Recent GPS Track")
    st.map(df[["latitude", "longitude"]].tail(30), zoom=13)
with right:
    st.subheader("Speed History")
    fig = px.line(df.tail(60), x="timestamp", y="speed_kmh", markers=True)
    st.plotly_chart(fig, width="stretch")

st.subheader("Telemetry Log")
st.dataframe(df.tail(100), width="stretch")