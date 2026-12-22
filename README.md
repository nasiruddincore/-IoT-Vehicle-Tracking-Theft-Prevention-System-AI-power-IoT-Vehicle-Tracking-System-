# IoT Vehicle Tracking & Theft Prevention System

Real-time GPS vehicle tracking, Haversine geofencing, remote ignition lock/unlock control, and a Streamlit command center—paired with ESP32 + NEO-6M firmware and a hardware-free Python simulator.

## Project Layout
- `firmware/esp32_tracker.ino` — ESP32 UART2 GPS parser, MQTT client, and relay control.
- `python_simulation/gps_tracker_sim.py` — Emulates GPS telemetry, fuel drain, and theft/geofence alerts.
- `dashboard/app.py` — Streamlit operator UI with live map, speed chart, logs, and lock/unlock switch.
- `docs/` — Wiring safety notes and viva/interview Q&A.
- `data/` — Runtime CSV telemetry and command state (auto-created).
- `outputs/` — Exported reports and summaries (auto-created).

## Quick Start
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env

# Terminal 1: Simulator
python python_simulation/gps_tracker_sim.py

# Terminal 2: Dashboard
streamlit run dashboard/app.py