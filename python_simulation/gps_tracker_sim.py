import csv, math, os, time
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CSV_PATH = os.path.join(DATA_DIR, "vehicle_telemetry.csv")
CMD_PATH = os.path.join(DATA_DIR, "vehicle_commands.txt")

HOME_LAT, HOME_LON = 30.7333, 76.7794
RADIUS_M = 200.0
FIELDS = ["timestamp","device_id","latitude","longitude","speed_kmh","fuel_level","engine_state","distance_m","theft_alert","maps_url"]

def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def main():
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(CMD_PATH):
        open(CMD_PATH, "w", encoding="utf-8").write("UNLOCKED")
    write_hdr = not os.path.exists(CSV_PATH) or os.path.getsize(CSV_PATH) == 0
    lat, lon, fuel, step = HOME_LAT, HOME_LON, 84.0, 0
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if write_hdr:
            w.writeheader(); f.flush()
        while True:
            state = open(CMD_PATH, encoding="utf-8").read().strip().upper()
            state = "LOCKED" if state == "LOCKED" else "UNLOCKED"
            step += 1
            if state == "LOCKED":
                speed = 0.0
            else:
                lat += 0.00045; lon += 0.00035
                speed = 42.0 + (step % 7) * 2.5
                fuel = max(5.0, round(fuel - 0.05, 2))
            dist = haversine_m(HOME_LAT, HOME_LON, lat, lon)
            alert = "THEFT: Movement While Locked" if (state == "LOCKED" and speed > 2.0) else ("GEOFENCE BREACH" if dist > RADIUS_M else "OK")
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            w.writerow({"timestamp":ts,"device_id":"VEHICLE-GPS-01","latitude":round(lat,6),"longitude":round(lon,6),"speed_kmh":round(speed,2),"fuel_level":fuel,"engine_state":state,"distance_m":round(dist,1),"theft_alert":alert,"maps_url":f"https://maps.google.com/?q={lat:.6f},{lon:.6f}"})
            f.flush()
            print(f"[{ts}] {lat:.6f}, {lon:.6f} | {speed:.1f} km/h | {state} | {alert}")
            time.sleep(2)

if __name__ == "__main__":
    main()
