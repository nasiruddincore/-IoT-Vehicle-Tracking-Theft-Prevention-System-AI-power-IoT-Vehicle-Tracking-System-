# Bug & Security Report — IoT Vehicle Tracking & Theft Prevention System

- **Upstream repo:** `nasiruddincore/-IoT-Vehicle-Tracking-Theft-Prevention-System-AI-power-IoT-Vehicle-Tracking-System-` (branch `master`, 2 commits)
- **Local copy:** `C:\Users\RajeshPatel\iot-vehicle-tracker\app`
- **Setup performed:** downloaded repo archive (no `git` on machine), created `.venv` (Python 3.14.6), installed `requirements.txt`, copied `.env.example` → `.env`, verified dashboard with Streamlit `AppTest` and a live `streamlit run`, ran the simulator.
- **Scope:** `dashboard/app.py`, `python_simulation/gps_tracker_sim.py`, `firmware/firmware/esp32_tracker.ino`, `.env.example`, `requirements.txt`, repo layout / data files. The nested duplicate copies (`dashboard/dashboard/app.py`, `python_simulation/python_simulation/gps_tracker_sim.py`, `data/data/...`, `docs/docs/...`) were reviewed too.
- **Date:** 2026-12-22

> Severity = impact on this system's stated purpose (theft prevention / remote immobilizer). Several items were reproduced live; reproduction notes are included.

---

## Summary

| Severity | Count | Headline |
|---|---|---|
| Critical | 3 | Open MQTT immobilizer control; unauthenticated dashboard on all interfaces; fail-open relay loses lock on power loss |
| High | 5 | Theft-while-locked detection is dead code; dashboard controls never reach hardware; torn CSV causes false theft alerts and `nan` KPIs; stored XSS from telemetry; lock command can be silently lost (non-atomic write) |
| Medium | 9 | Geofence origin/radius drift, alert masking & non-stickiness, blocking auto-refresh, unbounded CSV, inconsistent sim kinematics, blocking Wi-Fi reconnect, MQTT client-id collisions, stale/absent status (no LWT), committed telemetry & duplicated tree |

---

## CRITICAL

### C1. Unauthenticated, plaintext, shared-topic MQTT immobilizer (anyone on the internet can lock/unlock any vehicle)
**Where:** `firmware/firmware/esp32_tracker.ino:5-8, 34-45, 58-64, 76, 102-104`; `.env.example:6-11`

The ESP32 subscribes to `vehicle/control` on the **public** broker `broker.hivemq.com:1883` with:
- **no authentication** (no username/password, no client certs),
- **no TLS** (port 1883, plaintext),
- **no per-device topic** (all vehicles share `vehicle/control`, `vehicle/status`, `vehicle/data`), and
- **no payload token/signature/HMAC**, even though `.env.example:11` defines `SECURITY_TOKEN` — that variable is referenced nowhere in the firmware or Python code.

`handleMqttMessage()` accepts any payload whose trimmed text is `LOCK` or `UNLOCK` and immediately energizes/de-energizes the ignition relay. A single publish to the public topic therefore immobilizes (or unlocks) every vehicle running this firmware. Retained messages can also be pre-planted so that a vehicle locks itself the moment it connects.

**Repro (conceptual, no hardware needed):** `mosquitto_pub -h broker.hivemq.com -t vehicle/control -m UNLOCK` → any subscribed ESP32 unlocks; the firmware then publishes `UNLOCKED` retained to `vehicle/status`.

**Fix:** use a private broker over TLS (8883) with per-device credentials, per-device topics (`vehicle/{id}/control`), signed commands (HMAC with a per-device secret or mutual TLS), reject unsigned/stale commands, and verify `SECURITY_TOKEN`/HMAC in `handleMqttMessage()`.

---

### C2. Dashboard requires no authentication and is reachable from the network
**Where:** `.streamlit/config.toml` (no `server.address`), `dashboard/app.py:100-103, 120-127`

Streamlit's default binds to **all interfaces**. Verified by launching the app:

```
Local URL: http://localhost:8599
Network URL: http://192.168.0.4:8599
External URL: http://49.206.39.178:8599
Uvicorn server started on :::8599
GET http://127.0.0.1:8599/_stcore/health -> ok
```

The page has no login, no CSRF protection, no role check, and a one-click **“Emergency Lock Engine” / “Unlock Engine”** button that writes the command file for any visitor. Anyone on the LAN (or the internet if the port is forwarded, as the External URL shows) can immobilize a moving vehicle or unlock a parked one. Combined with C1 this is the same class of impact, but through a second, unauthenticated path.

**Fix:** bind `server.address = "127.0.0.1"` in `.streamlit/config.toml` unless behind an authenticated reverse proxy with TLS; add authentication (Streamlit OIDC / `st.login` or reverse-proxy auth) and CSRF protection before exposing any control action; require re-confirmation for lock/unlock.

---

### C3. Immobilizer is fail-open: power loss / reboot / wire cut releases the lock
**Where:** `firmware/firmware/esp32_tracker.ino:22, 34-36, 73, 62`

- `engineLocked` is initialized to `false` at boot.
- `setup()` writes `RELAY_UNLOCKED` (HIGH) to the relay pin.
- On connect, the firmware publishes `"UNLOCKED"` retained to `vehicle/status`.

The relay is only energized while the MCU is powered and running. A thief who pulls power to the tracker, removes the fuse, or causes a reset returns the relay to its de-energized (unlocked) state — the immobilizer is trivially bypassed by cutting one wire. The retained `UNLOCKED` status also makes the server believe the car is deliberately unlocked.

**Fix:** persist lock state (NVS/Preferences + retained MQTT status read on connect), and make the relay **fail-safe locked** for an immobilizer (energize-to-unlock is the safer default; if the hardware is active-low kit relay, add a hardware failsafe). At minimum, treat loss of tracker heartbeat as `LOCKED` and alert.

---

## HIGH

### H1. “THEFT: Movement While Locked” alert is unreachable dead code — core theft detection never fires
**Where:** `python_simulation/gps_tracker_sim.py:34-41`; `python_simulation/python_simulation/gps_tracker_sim.py:71-85`

```python
if state == "LOCKED":
    speed = 0.0
else:
    lat += 0.00045; lon += 0.00035
    speed = 42.0 + (step % 7) * 2.5
...
alert = "THEFT: Movement While Locked" if (state == "LOCKED" and speed > 2.0) else ...
```

When `LOCKED`, `speed` is forced to `0.0` and the position is frozen, so `state == "LOCKED" and speed > 2.0` can never be true. The flagship “motion while locked” theft alert can never be emitted.

**Reproduced live:** set `data/vehicle_commands.txt` to `LOCKED`, ran the simulator 6 s → all rows logged `speed=0.0, distance_m=0.0, theft_alert=OK`; no movement and no alert.

**Fix:** the simulator should model a thief moving the vehicle *while* `LOCKED` (advance position, set speed > 0, then alert), or emit the alert from the actual movement vector between samples when locked.

---

### H2. Dashboard lock/unlock buttons cannot reach real hardware (no MQTT path at all)
**Where:** `dashboard/app.py:100-103, 120-127`; `requirements.txt`; README line 15 (“synced with `data\vehicle_commands.txt` and MQTT topics”)

The dashboard only writes a local text file. There is **no MQTT client anywhere in the Python code or requirements** (grep across the repo: no `paho-mqtt`, `mqtt`, `publish`, or socket code in `dashboard/`). The ESP32 firmware only listens to `vehicle/control`; it never reads `vehicle_commands.txt`. So the README's “Remote Control: Sidebar lock/unlock controls synced with … MQTT topics” is not implemented: on real hardware the button is a no-op, and only the simulator reacts to it. A user who believes the engine is locked is being shown a false sense of security.

**Fix:** add an MQTT publisher (signed commands from C1's fix) to the control action, show acknowledgement from `vehicle/status` with a timestamp, and treat “not acknowledged” as a visible error rather than a success rerun.

---

### H3. Torn / partial CSV row from concurrent read+write causes false theft alerts and `nan` KPIs
**Where:** `dashboard/app.py:142-167`; simulator `gps_tracker_sim.py:26-44`

The simulator appends and flushes one row at a time while the dashboard re-reads the whole CSV on every rerun (and every 3 s in auto-refresh) with `pd.read_csv(CSV_PATH)` and no retry/validation. Reproduced by appending a truncated row (as a concurrent write would produce):

- `pd.read_csv` returns a last row with `nan` for `speed_kmh`, `fuel_level`, `engine_state`, `distance_m`, `theft_alert`, `maps_url`.
- `alert_text = str(latest["theft_alert"])` becomes `"nan"`, and `is_alert = alert_text != "OK"` is `True` → a **false “Active Theft/Geofence Alert: nan (0.0 m from geofence origin)” is displayed**.
- The Engine KPI renders `nan` (verified in `AppTest` output: `kpi-value">nan</div>`).

A save in progress can equally hide a real alert or crash the page on a malformed row (no `try/except` around `read_csv`). For a theft-prevention console, spurious alarms and blank state erode trust and can mask a genuine breach.

**Fix:** write telemetry atomically (write temp file + `os.replace`, or a proper SQLite/embedded DB), have the dashboard retry/skip malformed trailing rows (`on_bad_lines`/`skipfooter` or read only complete lines), validate columns, and compute `is_alert` from explicit alert values only (`theft_alert not in ("OK", None)` and not NaN).

---

### H4. Stored XSS: telemetry fields are rendered with `unsafe_allow_html=True`
**Where:** `dashboard/app.py:159-167, 241`

```python
k1.markdown(f'...<div class="kpi-value">{latest["device_id"]}</div>...', unsafe_allow_html=True)
...
st.markdown(f"[📍 Open Latest Coordinates in Google Maps]({latest['maps_url']})")
```

`device_id`, `engine_state` and `theft_alert` come straight from `data/vehicle_telemetry.csv` and are interpolated into HTML with `unsafe_allow_html=True`. Reproduced with `AppTest`: setting `device_id` to `<img src=x onerror="..."><script>alert(document.cookie)</script>` and `engine_state` to `<b style="color:red">HACKED</b>` results in that raw markup being passed to the frontend as an HTML block (`allow_html=True`).

Because the telemetry file is a plain append-only CSV fed by hardware/simulator/any local process, and because the page hosts the engine lock/unlock control, an injected script can drive the Streamlit control (same-origin) to lock the engine while driving or unlock a parked car. `maps_url` is also used unvalidated inside a Markdown link; a `javascript:` or breaking `)` value is dangerous/format-breaking.

**Fix:** do not use `unsafe_allow_html` for data values; use `st.metric` / `html.escape()` on every interpolated field; validate `maps_url` against an allow-list of schemes/hosts (`https://maps.google.com/...`) before rendering as a link.

---

### H5. Lock command can be silently lost: non-atomic command-file write
**Where:** `dashboard/app.py:100-103`; `gps_tracker_sim.py:31`

```python
with open(CMD_PATH, "w", encoding="utf-8") as f:
    f.write(cmd)
```

`open(..., "w")` truncates the file before writing. The simulator reads `vehicle_commands.txt` every loop iteration (2 s). If it reads between truncation and write, it sees an empty file → `"LOCKED" if state == "LOCKED" else "UNLOCKED"` → `UNLOCKED`, so the emergency lock is silently dropped (or an unlock is dropped, leaving the vehicle locked). There is no acknowledgement or re-read confirmation in the dashboard.

**Fix:** atomic write (`tempfile` in same dir + `os.replace`), retry/verify in the dashboard, and ideally move commands onto a queue (MQTT with signing per C1) rather than a polled text file.

---

## MEDIUM

### M1. Geofence origin and radius in the dashboard drift from configuration
**Where:** `dashboard/app.py:174-175, 180, 167`; `gps_tracker_sim.py:9-10, 25`; `.env.example:3-5`

- The map geofence is drawn at `origin_lat = df.iloc[0]["latitude"]` / `df.iloc[0]["longitude"]` — the **first row in the CSV** — while the simulator computes `distance_m` from its hard-coded `HOME_LAT, HOME_LON`. If the CSV starts mid-trip, is truncated/rotated, or rows are prepended (e.g., the exported snapshot re-imported), the painted circle and the alert distance disagree.
- The polygon radius is hard-coded `200.0` (`circle_polygon(..., 200.0)`) and the alert message claims “from geofence origin”, ignoring `GEOFENCE_RADIUS_M` from `.env.example`.
- `dashboard/app.py` and the top-level `python_simulation/gps_tracker_sim.py` never call `load_dotenv` (only the nested duplicate copies do), so `.env` is ignored by the documented run path. Verified: the README says copy `.env.example` (`HOME_LAT=30.9010, HOME_LON=75.8573`), but rows logged by the simulator are at `30.7333, 76.7794` (its hard-coded home).

**Fix:** load `.env` in both entry points, derive origin/radius from the same config (persist home in telemetry or a config row), pass `GEOFENCE_RADIUS_M` into `circle_polygon`, and compute alerts in one place.

### M2. Alert precedence and non-sticky alerts can hide a theft
**Where:** `python_simulation/gps_tracker_sim.py:41`; `python_simulation/python_simulation/gps_tracker_sim.py:80-85`; `dashboard/app.py:154-167`

- The branch order means that if the vehicle is locked and outside the radius, only `GEOFENCE BREACH` is reported; the theft condition is never evaluated/masked.
- The dashboard shows alerts only for `df.iloc[-1]`. A geofence breach or “movement while locked” disappears the instant a later row is `OK`, and there is no acknowledgement/history, so a brief event can be missed during a refresh or when nobody is looking. General `alert_count` exists only in the outputs tab.
**Fix:** keep alerts sticky until acknowledged, keep an event log (first/last seen, max distance), and give theft priority over generic geofence breach.

### M3. Auto-refresh blocks the script thread and resets UI state
**Where:** `dashboard/app.py:302-305`

```python
if auto_refresh:
    time.sleep(3)
    st.rerun()
```
The script sleeps 3 s per rerun, holding the worker, then forces a full rerun; the active tab and any transient widget state reset to defaults every 3 s (the selected tab, scroll position, and export confirmations are lost). Under multiple viewers, each session occupies a thread in sleep. Use `st.fragment(run_every="3s")` / `@st.fragment` for polling instead.

### M4. Unbounded telemetry CSV + full-file reads every 3 s
**Where:** simulator append loop; `dashboard/app.py:142, 247, 258, 282, 294`

The simulator never rotates/truncates `vehicle_telemetry.csv`; the dashboard reads the entire file into pandas on every rerun (including 3 s auto-refresh) and builds full charts before `.tail(60/100/500)`. At one row per 2 s this grows ~43k rows/day; the app's cost and memory grow without bound, while only the last 60/100 rows are ever shown. Add retention (rotation or SQLite) and read only the needed tail.

### M5. Simulator speed does not match position changes (geofence analytics inconsistent)
**Where:** `gps_tracker_sim.py:37-39`

Each 2 s tick moves `lat += 0.00045` (~50 m, i.e. ~90 km/h northbound) while logging `speed_kmh = 42…57`. `distance_m` grows ~25 m/s, which is impossible at the logged speed. Trip analytics, “max/avg speed”, and time-to-geofence-breach derived from this data are wrong. Move by `speed_mps * dt` and derive `speed_kmh` from the displacement (or fix `dt`).

### M6. ESP32 Wi-Fi reconnect loop blocks GPS parsing and the MQTT loop for 15 s
**Where:** `firmware/firmware/esp32_tracker.ino:48-56`

`ensureConnections()` is called from `loop()` and busy-waits `while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) delay(250)`. During this window `mqttClient.loop()` is not serviced (keepalive can time out), the GPS UART is not drained (64/256-byte hardware buffer overflows → loss of fix/sentences), and relay/status updates stop. Use a non-blocking reconnect state machine (track `lastAttemptMs`), `WiFi.setAutoReconnect(true)`, and a watchdog.

### M7. MQTT client ID generated from unseeded `random()` → reconnect collisions
**Where:** `firmware/firmware/esp32_tracker.ino:59`

`String clientId = "esp32-tracker-" + String(random(1000, 9999));` — `random()` is never seeded (or seed from `esp_random()`/MAC), so the same device gets the same ID after every reset. Multiple devices share the small space, and a duplicate ID makes the broker disconnect the existing session (commands can be lost, status flaps). It is also not derived from the device MAC/ID and carries no auth. Use a stable per-device client ID based on the eFuse MAC with credentials.

### M8. Stale/untrusted status: no Last Will, no heartbeat-freshness check
**Where:** `firmware/firmware/esp32_tracker.ino:40, 44, 62, 90-104`; `dashboard/app.py:154`

Status is published retained only on connect and on command; there is no MQTT Last Will (`vehicle/status` → `OFFLINE`), no timestamp in status/data, and no watchdog. If the tracker crashes, loses power, or loses Wi-Fi, the broker keeps showing `UNLOCKED`/`LOCKED` forever, and the dashboard will show whatever rows happen to be in the CSV with no “stale telemetry” indication. For a theft-prevention system, “silence” must be an alert, not a normal state.
**Fix:** configure LWT `OFFLINE` retained, include `uptime`/`ts` in payloads, and flag stale data in the dashboard when the newest row is older than N intervals.

### M9. Committed telemetry in `vehicle_commands.txt` + duplicated nested repository tree
**Where:** `data/data/data/vehicle_commands.txt:1-2`; nested `dashboard/dashboard/`, `python_simulation/python_simulation/`, `firmware/firmware/`, `docs/docs/docs/`, `assets/assets/assets/`, `data/data/data/`

The checked-in `vehicle_commands.txt` actually contains a **CSV telemetry row** (`timestamp,device_id,latitude,...`), not a command. As shipped, `read_command()` in the simulator reads that file, fails the `== "LOCKED"` test, and returns `UNLOCKED`; an earlier lock state would be silently ignored, and the dashboard's `get_command()` does the same. One command row from the earlier simulation run is also committed with real coordinates, and `.gitignore`'s `data/*.csv` / `data/*.txt` only match the top-level `data/`, not the nested duplicated folders — so runtime data is published to a public repo. The repo also contains two divergent copies of the simulator and dashboard (e.g., top-level sim 49 lines with hard-coded home/no dotenv vs nested sim 109 lines with dotenv; dashboard 305 lines vs 87 lines); README commands can run either depending on cwd. This looks like an upload/packaging accident (double-nested folders). Clean the tree to a single copy, fix `.gitignore` (`data/**/*.csv`, `**/data/*.txt`), remove committed runtime data, and reset `vehicle_commands.txt` to a valid command or delete it.

---

## Suggested fix order

1. **C1 / C2 / C3** — lock down MQTT (private TLS broker, per-device topics and signed commands), bind Streamlit to localhost + add auth, make the relay fail-safe locked / persist state across power loss.
2. **H1 / H2 / H5** — fix the dead theft-while-locked logic, wire the dashboard control to the real MQTT command path with acknowledgement, make command persistence atomic.
3. **H3 / H4** — atomic telemetry persistence + tolerant/validated CSV parsing + NaN-safe alert logic; remove `unsafe_allow_html` from data rendering (escape/validate).
4. **M1–M9** — config-driven geofence, sticky alerts, fragment-based refresh, retention/rotation, realistic simulator kinematics, non-blocking Wi-Fi reconnect, stable client IDs + LWT/stale detection, clean repo layout and `.gitignore`.

## Reproduced-live evidence (environment)

- Simulator with `LOCKED` command → 4 rows over 6 s: `speed 0.0`, `distance 0.0`, `theft_alert OK`; no `THEFT: Movement While Locked` row possible.
- Dashboard via `streamlit.testing.v1.AppTest` with a truncated trailing CSV row → error banner: `Active Theft/Geofence Alert: nan (0.0 m from geofence origin)` and Engine KPI `nan`.
- Dashboard via `AppTest` with HTML in `device_id` / `engine_state` → raw `<img ...><script>...</script>` / `<b>` present in the rendered markdown block with `allow_html=True`.
- `streamlit run` default launch → `Uvicorn server started on :::8599`, `Network URL: http://192.168.0.4:8599`, `External URL: http://49.206.39.178:8599`, health endpoint reachable on `127.0.0.1:8599`.
- Checked-in `data/data/data/vehicle_commands.txt` contents = CSV telemetry header + 1 row.
