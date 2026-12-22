#include <WiFi.h>
#include <PubSubClient.h>
#include <TinyGPSPlus.h>

const char* WIFI_SSID = "Your_SSID";
const char* WIFI_PASS = "Your_Password";
const char* MQTT_HOST = "broker.hivemq.com";
const uint16_t MQTT_PORT = 1883;

constexpr int GPS_RX = 16;
constexpr int GPS_TX = 17;
constexpr int RELAY_PIN = 25;
constexpr int BUZZER_PIN = 26;
constexpr uint8_t RELAY_LOCKED = LOW;
constexpr uint8_t RELAY_UNLOCKED = HIGH;

HardwareSerial gpsSerial(2);
WiFiClient netClient;
PubSubClient mqttClient(netClient);
TinyGPSPlus gps;

bool engineLocked = false;
unsigned long lastPublishMs = 0;

void handleMqttMessage(char* topic, byte* payload, unsigned int length) {
  (void)topic;
  String cmd;
  cmd.reserve(length);
  for (unsigned int i = 0; i < length; i++) {
    cmd += static_cast<char>(payload[i]);
  }
  cmd.trim();

  if (cmd == "LOCK") {
    engineLocked = true;
    digitalWrite(RELAY_PIN, RELAY_LOCKED);
    digitalWrite(BUZZER_PIN, HIGH);
    delay(150);
    digitalWrite(BUZZER_PIN, LOW);
    mqttClient.publish("vehicle/status", "LOCKED", true);
  } else if (cmd == "UNLOCK") {
    engineLocked = false;
    digitalWrite(RELAY_PIN, RELAY_UNLOCKED);
    mqttClient.publish("vehicle/status", "UNLOCKED", true);
  }
}

void ensureConnections() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_SSID, WIFI_PASS);
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
      delay(250);
    }
  }

  if (WiFi.status() == WL_CONNECTED && !mqttClient.connected()) {
    String clientId = "esp32-tracker-" + String(random(1000, 9999));
    if (mqttClient.connect(clientId.c_str())) {
      mqttClient.subscribe("vehicle/control");
      mqttClient.publish("vehicle/status", engineLocked ? "LOCKED" : "UNLOCKED", true);
    }
  }
}

void setup() {
  Serial.begin(115200);
  gpsSerial.begin(9600, SERIAL_8N1, GPS_RX, GPS_TX);

  pinMode(RELAY_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, RELAY_UNLOCKED);
  digitalWrite(BUZZER_PIN, LOW);

  mqttClient.setServer(MQTT_HOST, MQTT_PORT);
  mqttClient.setCallback(handleMqttMessage);
}

void loop() {
  ensureConnections();
  if (mqttClient.connected()) {
    mqttClient.loop();
  }

  while (gpsSerial.available() > 0) {
    gps.encode(gpsSerial.read());
  }

  if (gps.location.isValid() && millis() - lastPublishMs >= 2000) {
    lastPublishMs = millis();
    char payload[192];
    snprintf(
        payload,
        sizeof(payload),
        "{\"device_id\":\"VEHICLE-GPS-01\",\"lat\":%.6f,\"lon\":%.6f,\"speed_kmh\":%.2f,\"locked\":%s}",
        gps.location.lat(),
        gps.location.lng(),
        gps.speed.kmph(),
        engineLocked ? "true" : "false"
    );
    if (mqttClient.connected()) {
      mqttClient.publish("vehicle/data", payload);
    }
    Serial.println(payload);
  }
}