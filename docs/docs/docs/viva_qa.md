# Viva & Interview Q&A

- **Why Haversine instead of Euclidean coordinate distance?** Degree spacing changes with latitude; Haversine computes true surface meters for geofence boundaries.
- **Why separate simulation and firmware?** Enables CI/UI demos and geofence regression testing without risking live vehicle wiring.
- **How do you prevent relay chatter on Wi-Fi drops?** Keep `engineLocked` state in memory/retained MQTT status, add reconnect timeouts, and use explicit `RELAY_LOCKED` / `RELAY_UNLOCKED` constants.