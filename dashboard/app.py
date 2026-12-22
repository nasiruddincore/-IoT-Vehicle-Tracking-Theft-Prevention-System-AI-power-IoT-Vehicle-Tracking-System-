import json
import math
import os
import pandas as pd
import plotly.express as px
import pydeck as pdk
import streamlit as st

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, "data", "vehicle_telemetry.csv")
CMD_PATH = os.path.join(BASE_DIR, "data", "vehicle_commands.txt")
OUT_DIR = os.path.join(BASE_DIR, "outputs")

st.set_page_config(
    page_title="IoT Vehicle Tracking — Satellite Command",
    page_icon="🛰️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp {
        background:
            radial-gradient(circle at 10% 15%, rgba(34, 211, 238, 0.18), transparent 36%),
            radial-gradient(circle at 88% 12%, rgba(236, 72, 153, 0.18), transparent 38%),
            radial-gradient(circle at 82% 85%, rgba(16, 185, 129, 0.16), transparent 40%),
            radial-gradient(circle at 20% 85%, rgba(245, 158, 11, 0.14), transparent 38%),
            linear-gradient(145deg, #070b14 0%, #0e1629 55%, #16102b 100%) !important;
        background-attachment: fixed !important;
    }
    .hero-banner {
        background: linear-gradient(120deg, #0891b2 0%, #6d28d9 52%, #db2777 100%);
        padding: 22px 26px;
        border-radius: 18px;
        border: 1px solid rgba(255, 255, 255, 0.18);
        box-shadow: 0 14px 32px rgba(0, 0, 0, 0.42);
        margin-bottom: 18px;
    }
    .hero-banner h1 {
        margin: 0 0 6px 0;
        color: #ffffff !important;
        font-size: 1.9rem;
    }
    .hero-banner p {
        margin: 0;
        color: rgba(255, 255, 255, 0.92) !important;
        font-size: 0.98rem;
    }
    .kpi-card {
        border-radius: 15px;
        padding: 14px 16px;
        border: 1px solid rgba(255, 255, 255, 0.14);
        box-shadow: 0 10px 24px rgba(0, 0, 0, 0.32);
        margin-bottom: 10px;
    }
    .kpi-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        opacity: 0.9;
        color: #f8fafc;
    }
    .kpi-value {
        font-size: 1.45rem;
        font-weight: 700;
        color: #ffffff;
        margin-top: 4px;
    }
    .kpi-cyan { background: linear-gradient(135deg, rgba(6, 182, 212, 0.32), rgba(15, 23, 42, 0.9)); border-left: 5px solid #22d3ee; }
    .kpi-emerald { background: linear-gradient(135deg, rgba(16, 185, 129, 0.30), rgba(15, 23, 42, 0.9)); border-left: 5px solid #34d399; }
    .kpi-amber { background: linear-gradient(135deg, rgba(245, 158, 11, 0.30), rgba(15, 23, 42, 0.9)); border-left: 5px solid #fbbf24; }
    .kpi-violet { background: linear-gradient(135deg, rgba(139, 92, 246, 0.32), rgba(15, 23, 42, 0.9)); border-left: 5px solid #a78bfa; }
    .kpi-rose { background: linear-gradient(135deg, rgba(244, 63, 94, 0.34), rgba(15, 23, 42, 0.9)); border-left: 5px solid #fb7185; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero-banner">
        <h1>🛰️ IoT Vehicle Tracking & Theft Prevention Command Center</h1>
        <p>Satellite telemetry, Haversine geofencing, remote ignition lock/unlock, and exportable trip outputs</p>
    </div>
    """,
    unsafe_allow_html=True,
)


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


def circle_polygon(center_lat: float, center_lon: float, radius_m: float = 200.0, points: int = 48):
    coords = []
    for i in range(points + 1):
        bearing = 2 * math.pi * i / points
        d_lat = (radius_m / 6_371_000.0) * math.cos(bearing)
        d_lon = (radius_m / (6_371_000.0 * math.cos(math.radians(center_lat)))) * math.sin(bearing)
        coords.append([center_lon + math.degrees(d_lon), center_lat + math.degrees(d_lat)])
    return [coords]


current_cmd = get_command()
st.sidebar.header("🎛️ Security & Map Controls")
st.sidebar.markdown(f"Engine State: **`{current_cmd}`**")

if current_cmd == "UNLOCKED":
    if st.sidebar.button("🔒 Emergency Lock Engine", type="primary", use_container_width=True):
        set_command("LOCKED")
        st.rerun()
else:
    if st.sidebar.button("🔓 Unlock Engine", use_container_width=True):
        set_command("UNLOCKED")
        st.rerun()

map_mode = st.sidebar.radio(
    "Map Layer",
    ["Satellite (Esri Imagery)", "Dark Neon (Carto)"],
    index=0,
)
auto_refresh = st.sidebar.checkbox("Auto-refresh every 3s", value=False)
if st.sidebar.button("🔄 Refresh Now", use_container_width=True):
    st.rerun()

if not os.path.exists(CSV_PATH) or os.path.getsize(CSV_PATH) == 0:
    st.info("Waiting for telemetry rows from `python_simulation\\gps_tracker_sim.py`...")
    st.stop()

df = pd.read_csv(CSV_PATH)
if df.empty:
    st.warning("Telemetry CSV has no rows yet.")
    st.stop()

df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
df["speed_kmh"] = pd.to_numeric(df["speed_kmh"], errors="coerce").fillna(0.0)
df["fuel_level"] = pd.to_numeric(df["fuel_level"], errors="coerce").fillna(0.0)
df["distance_m"] = pd.to_numeric(df["distance_m"], errors="coerce").fillna(0.0)
df = df.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)

latest = df.iloc[-1]
alert_text = str(latest["theft_alert"])
is_alert = alert_text != "OK"

k1, k2, k3, k4, k5 = st.columns(5)
k1.markdown(f'<div class="kpi-card kpi-cyan"><div class="kpi-label">Device</div><div class="kpi-value">{latest["device_id"]}</div></div>', unsafe_allow_html=True)
k2.markdown(f'<div class="kpi-card kpi-emerald"><div class="kpi-label">Speed</div><div class="kpi-value">{latest["speed_kmh"]:.1f} km/h</div></div>', unsafe_allow_html=True)
k3.markdown(f'<div class="kpi-card kpi-amber"><div class="kpi-label">Fuel Level</div><div class="kpi-value">{latest["fuel_level"]:.1f}%</div></div>', unsafe_allow_html=True)
k4.markdown(f'<div class="kpi-card kpi-violet"><div class="kpi-label">Engine</div><div class="kpi-value">{latest["engine_state"]}</div></div>', unsafe_allow_html=True)
alert_cls = "kpi-rose" if is_alert else "kpi-emerald"
k5.markdown(f'<div class="kpi-card {alert_cls}"><div class="kpi-label">Status</div><div class="kpi-value">{alert_text}</div></div>', unsafe_allow_html=True)

if is_alert:
    st.error(f"⚠️ Active Theft/Geofence Alert: {alert_text} ({latest['distance_m']:.1f} m from geofence origin)")

tab_map, tab_analytics, tab_outputs = st.tabs(["🛰️ Live Satellite Map", "📈 Multi-Color Analytics", "📦 Outputs & Export"])

with tab_map:
    trail_df = df.tail(60)
    path_coords = trail_df[["longitude", "latitude"]].values.tolist()
    origin_lat = float(df.iloc[0]["latitude"])
    origin_lon = float(df.iloc[0]["longitude"])

    layers = [
        pdk.Layer(
            "PolygonLayer",
            data=[{"polygon": circle_polygon(origin_lat, origin_lon, 200.0)}],
            get_polygon="polygon",
            get_fill_color=[34, 211, 238, 45],
            get_line_color=[34, 211, 238, 220],
            line_width_min_pixels=2,
        ),
        pdk.Layer(
            "PathLayer",
            data=[{"path": path_coords}],
            get_path="path",
            get_color=[236, 72, 153, 230],
            width_min_pixels=4,
        ),
        pdk.Layer(
            "ScatterplotLayer",
            data=[
                {
                    "lat": float(latest["latitude"]),
                    "lon": float(latest["longitude"]),
                    "label": f"{latest['device_id']} ({latest['speed_kmh']} km/h)",
                }
            ],
            get_position=["lon", "lat"],
            get_color=[251, 191, 36, 240] if not is_alert else [244, 63, 94, 255],
            get_radius=32,
            pickable=True,
        ),
    ]

    if map_mode.startswith("Satellite"):
        tile_layer = pdk.Layer(
            "TileLayer",
            data="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            min_zoom=0,
            max_zoom=19,
            tile_size=256,
        )
        deck = pdk.Deck(
            layers=[tile_layer] + layers,
            initial_view_state=pdk.ViewState(
                latitude=float(latest["latitude"]),
                longitude=float(latest["longitude"]),
                zoom=15,
                pitch=35,
            ),
            tooltip={"text": "{label}"},
        )
    else:
        deck = pdk.Deck(
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            layers=layers,
            initial_view_state=pdk.ViewState(
                latitude=float(latest["latitude"]),
                longitude=float(latest["longitude"]),
                zoom=15,
                pitch=35,
            ),
            tooltip={"text": "{label}"},
        )

    st.pydeck_chart(deck, use_container_width=True)
    st.markdown(f"[📍 Open Latest Coordinates in Google Maps]({latest['maps_url']})")

with tab_analytics:
    c_left, c_right = st.columns(2)
    with c_left:
        fig_speed = px.area(
            df.tail(60),
            x="timestamp",
            y="speed_kmh",
            title="Speed Telemetry (km/h)",
            color_discrete_sequence=["#22d3ee"],
        )
        fig_speed.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.55)", font_color="#f8fafc")
        st.plotly_chart(fig_speed, use_container_width=True)

    with c_right:
        fig_dist = px.line(
            df.tail(60),
            x="timestamp",
            y="distance_m",
            markers=True,
            title="Geofence Distance (m)",
            color_discrete_sequence=["#f472b6"],
        )
        fig_dist.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.55)", font_color="#f8fafc")
        st.plotly_chart(fig_dist, use_container_width=True)

with tab_outputs:
    summary = {
        "device_id": str(latest["device_id"]),
        "records_logged": int(len(df)),
        "max_speed_kmh": float(df["speed_kmh"].max()),
        "avg_speed_kmh": round(float(df["speed_kmh"].mean()), 2),
        "max_distance_m": float(df["distance_m"].max()),
        "alert_count": int((df["theft_alert"] != "OK").sum()),
        "current_engine_state": current_cmd,
    }

    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.subheader("Telemetry Log")
        st.dataframe(df.tail(100), use_container_width=True)
    with col_b:
        st.subheader("Trip Summary JSON")
        st.json(summary)

    os.makedirs(OUT_DIR, exist_ok=True)
    csv_export = os.path.join(OUT_DIR, "telemetry_snapshot.csv")
    json_export = os.path.join(OUT_DIR, "trip_summary.json")

    exp1, exp2 = st.columns(2)
    with exp1:
        if st.button("💾 Save CSV to outputs/", use_container_width=True):
            df.tail(500).to_csv(csv_export, index=False)
            st.success(f"Saved `{csv_export}`")
    with exp2:
        if st.button("📄 Save JSON to outputs/", use_container_width=True):
            with open(json_export, "w", encoding="utf-8") as f:
                json.dump(summary, f, indent=2)
            st.success(f"Saved `{json_export}`")

if auto_refresh:
    import time
    time.sleep(3)
    st.rerun()