# 🛰️ IoT Vehicle Tracking & Theft Prevention System — AI power(IoT-Vehicle-Tracking-System)

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)
![ESP32](https://img.shields.io/badge/ESP32-IoT%20Firmware-E7352C?logo=espressif&logoColor=white)
![MQTT](https://img.shields.io/badge/MQTT-Telemetry-660066)
![Status](https://img.shields.io/badge/Status-Active%20Build-10B981)

> **AI power(IoT-Vehicle-Tracking-System):** Real-time GPS tracking, Haversine geofencing, remote ignition lock/unlock control, satellite visualization, and exportable trip analytics.

## ✨ Key Features
- 📡 **Live GPS & Telemetry:** Tracks latitude, longitude, speed, fuel level, engine state, and geofence distance.
- 🚨 **Theft & Geofence Alerts:** Flags movement outside the safe radius or motion while the engine is `LOCKED`.
- 🛰️ **Satellite & Neon Maps:** Interactive `pydeck` map layers with route trails, geofence boundary, and Google Maps links.
- 🔒 **Remote Control:** Sidebar lock/unlock controls synced with `data\vehicle_commands.txt` and MQTT topics.
- 📦 **Modern Outputs View:** Exportable `telemetry_snapshot.csv` and `trip_summary.json` files inside `outputs\`.
- 🧪 **Dual-Mode Ready:** Supports both ESP32/NEO-6M hardware and a zero-hardware Python simulation workflow[cite: 2, 3].

## 📂 Folder Structure
```text
IoT-Vehicle-Tracking-System/
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── assets/
│   ├── dashboard_home.png
│   └── architecture_diagram.png
├── data/
│   ├── vehicle_telemetry.csv
│   └── vehicle_commands.txt
├── docs/
│   ├── wiring_and_safety.md
│   └── viva_qa.md
├── firmware/
│   └── esp32_tracker.ino
├── python_simulation/
│   └── gps_tracker_sim.py
├── dashboard/
│   └── app.py
└── outputs/

⚡ PowerShell Setup & Execution
1. Environment & Dependencies
PowerShell

cd "F:\IIT DELHI-1\IIP Projects- Internet of Things-2026\IoT-Vehicle-Tracking-System"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }

2. Run (Two-Terminal Workflow)

Terminal 1 — Telemetry & Geofence Simulator (keep running):
PowerShell

cd "F:\IIT DELHI-1\IIP Projects- Internet of Things-2026\IoT-Vehicle-Tracking-System"
.\.venv\Scripts\Activate.ps1
python python_simulation\gps_tracker_sim.py

Terminal 2 — Streamlit Command Center:
PowerShell

cd "F:\IIT DELHI-1\IIP Projects- Internet of Things-2026\IoT-Vehicle-Tracking-System"
.\.venv\Scripts\Activate.ps1
python -m streamlit run dashboard\app.py

Open http://localhost:8501 in your browser.
🔌 Hardware Summary

    ESP32: UART2 GPS parsing, Wi-Fi/MQTT, and relay control (GPIO 25 relay, GPIO 26 buzzer)
    .

    NEO-6M GPS: TX -> GPIO 16 (RX2), RX -> GPIO 17 (TX2)
    .

    Power & Isolation: 12 V → 5 V buck converter, 1 A inline fuse, and optocoupler-isolated relay.
