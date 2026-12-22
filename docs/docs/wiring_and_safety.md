# Wiring & Vehicle Safety Notes

## Pin Connections (3.3 V Logic on ESP32)
- **NEO-6M GPS:** `VCC -> 3.3V` (or module 5V VIN if regulated), `GND -> GND`, `TX -> GPIO 16 (RX2)`, `RX -> GPIO 17 (TX2)`
- **Relay Module:** `IN -> GPIO 25`, `VCC -> 5V`, `GND -> GND`, `COM -> Ignition Feed`, `NO -> Ignition Output`
- **Active Buzzer:** `GPIO 26` (verify active-high vs. transistor driver)
- **Optional SIM800L:** Dedicated 4 V regulator (do not power from ESP32 3.3 V pin) + spare UART

## Electrical Precautions
- Step vehicle 12 V down to a regulated 5 V rail using an LM2596 buck converter with a **1 A inline fuse**.
- Use an optocoupler-isolated relay module and confirm active-LOW vs. active-HIGH polarity before wiring to a real starter circuit.
- Never commit `.env` or MQTT credentials to Git.