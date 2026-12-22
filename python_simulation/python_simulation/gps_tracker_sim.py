import csv
import math
import os
import time
from datetime import datetime, timezone
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DATA_DIR = os.path.join(BASE_DIR, "data")
CSV_PATH = os.path.join(DATA_DIR, "vehicle_telemetry.csv")
CMD_PATH = os.path.join(DATA_DIR, "vehicle_commands.txt")

DEVICE_ID = os.getenv("IOT_DEVICE_ID", "VEHICLE-GPS-01")
INTERVAL_SEC = float(os.getenv("UPDATE_INTERVAL", "2"))
HOME_LAT = float(os.getenv("HOME_LAT", "30.9010"))
HOME_LON = float(os.getenv("HOME_LON", "75.8573"))
GEOFENCE_RADIUS_M = float(os.getenv("GEOFENCE_RADIUS_M", "200.0"))

FIELDNAMES = [
    "timestamp",
    "device_id",
    "latitude",
    "longitude",
    "speed_kmh",
    "fuel_level",
    "engine_state",
    "distance_m",
    "theft_alert",
    "maps_url",
]


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_m = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius_m * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def read_command() -> str:
    if not os.path.exists(CMD_PATH):
        return "UNLOCKED"
    with open(CMD_PATH, "r", encoding="utf-8") as f:
        val = f.read().strip().upper()
    return "LOCKED" if val == "LOCKED" else "UNLOCKED"


def run_simulation() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(CMD_PATH):
        with open(CMD_PATH, "w", encoding="utf-8") as f:
            f.write("UNLOCKED")

    write_header = not os.path.exists(CSV_PATH) or os.path.getsize(CSV_PATH) == 0
    step = 0
    lat, lon, fuel = HOME_LAT, HOME_LON, 84.0

    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if write_header:
            writer.writeheader()
            f.flush()

        while True:
            state = read_command()
            step += 1
            if state == "LOCKED":
                speed = 0.0
            else:
                lat += 0.00045
                lon += 0.00035
                speed = 42.0 + (step % 7) * 2.5
                fuel = max(5.0, round(fuel - 0.05, 2))

            dist_m = haversine_meters(HOME_LAT, HOME_LON, lat, lon)
            if state == "LOCKED" and speed > 2.0:
                alert = "THEFT: Movement While Locked"
            elif dist_m > GEOFENCE_RADIUS_M:
                alert = "GEOFENCE BREACH"
            else:
                alert = "OK"

            ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            maps_url = f"https://maps.google.com/?q={lat:.6f},{lon:.6f}"
            writer.writerow(
                {
                    "timestamp": ts,
                    "device_id": DEVICE_ID,
                    "latitude": round(lat, 6),
                    "longitude": round(lon, 6),
                    "speed_kmh": round(speed, 2),
                    "fuel_level": fuel,
                    "engine_state": state,
                    "distance_m": round(dist_m, 1),
                    "theft_alert": alert,
                    "maps_url": maps_url,
                }
            )
            f.flush()
            print(f"[{ts}] {DEVICE_ID} | {lat:.6f}, {lon:.6f} | {speed:.1f} km/h | {state} | {alert}")
            time.sleep(INTERVAL_SEC)


if __name__ == "__main__":
    run_simulation()