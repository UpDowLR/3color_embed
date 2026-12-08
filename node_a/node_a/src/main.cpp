// =====================================================================
// Node A (แท่นชั่ง + เข็มชี้ถัง) - ESP32 #1   ส่งข้อมูลเข้า Pi ทาง WiFi/MQTT
//   HX711 + load cell 1 kg  : DT -> GPIO16, SCK -> GPIO4    (driver เขียนเอง = E8)
//   KY-032                  : OUT -> GPIO23                  (interrupt = E2)
//   SG90 360° (continuous) เข็มชี้ถัง : สัญญาณ -> GPIO18, แดง -> VIN, น้ำตาล -> GND
//     servo หมุนรอบตัวไม่รู้ตำแหน่งตัวเอง -> หมุนกลับไปชน "จุดชน" ที่ตำแหน่งพัก (170°) ก่อนทุกครั้ง
//     แล้วหมุนออกไปตามเวลา = (170 - มุม) x ms ต่อองศา  (ความคลาดเคลื่อนไม่สะสม)
//   KY-004 ปุ่มหยุด          : S -> GPIO19, + -> 3V3, - -> GND (M7)
// FreeRTOS 3 task + 2 queue (E1):
//   senseTask : อ่าน HX711 + KY-032 ทุก 1 s หรือทันทีที่ KY-032 เปลี่ยน -> qOut
//   netTask   : ดูแล WiFi + MQTT, ส่งข้อมูลทีละชุดแล้วรอ ACK จาก Pi (topic fg/ack/A)
//               ไม่ได้ ACK ส่งซ้ำ 3 ครั้ง ยังไม่ได้ = ค้างใน queue ส่งใหม่ทีหลัง (E4)
//               รับคำสั่ง servo จาก Pi (fg/cmd/A) -> qServo + ปุ่มหยุด + timeout 15 s (M7)
//   servoTask : รับมุมจาก qServo แล้วหมุนแบบจับเวลา หยุดทันทีถ้ากดปุ่มหยุด
// Serial Monitor: t = ตั้งศูนย์, <กรัม> = calibrate (เช่น 250), r = ล้าง calibrate
//   จูน servo: p140 = ลองชี้ 140°, h = กลับจุดพัก, k3.5 = ms ต่อองศา, u1500 = ค่าหยุด (us), d = กลับทิศ
// =====================================================================
#include <Arduino.h>
#include <Preferences.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ESP32Servo.h>
#include "secrets.h"

const int PIN_DT = 16, PIN_SCK = 4, PIN_IR = 23, PIN_SERVO = 18, PIN_STOP = 19;
const int REST_DEG = 170;
const int PARK = -1;                               // คำสั่งใน qServo: กลับจุดพัก
const uint32_t PI_TIMEOUT_MS = 15000;
const bool SIMULATE_WEIGHT = false;

struct Reading { uint32_t seq; float grams; uint8_t present; };

Preferences prefs;
WiFiClient net;
PubSubClient mqtt(net);
Servo servo;
QueueHandle_t qOut, qServo;
TaskHandle_t hSense;
volatile bool reqTare = false, reqReset = false;
volatile float reqCal = 0;
long offset = 0; float factor = 0;
volatile uint32_t ackedSeq = 0;
uint32_t lastPi = 0;
uint16_t lastRtt = 0;
volatile bool mqttUp = false;
volatile bool servoOn = false, stopped = false;     // servoOn = เข็มไม่ได้อยู่ที่จุดพัก
int stopUs = 1500, dirSign = 1; float msPerDeg = 3.0f;

// ---------- KY-032 interrupt ----------
void IRAM_ATTR onIR() { BaseType_t w = pdFALSE; vTaskNotifyGiveFromISR(hSense, &w); portYIELD_FROM_ISR(w); }
bool fruitPresent() { return digitalRead(PIN_IR) == LOW; }

// ---------- HX711 driver (bit-bang) ----------
portMUX_TYPE hxMux = portMUX_INITIALIZER_UNLOCKED;
bool hxRead(long &out) {
  uint32_t t = millis();
  while (digitalRead(PIN_DT) == HIGH) { if (millis() - t > 300) return false; vTaskDelay(1); }
  long v = 0;
  portENTER_CRITICAL(&hxMux);                 // SCK ค้าง HIGH > 60 us = HX711 ดับ ห้ามโดนขัด
  for (int i = 0; i < 24; i++) {
    digitalWrite(PIN_SCK, HIGH); delayMicroseconds(1);
    v = (v << 1) | digitalRead(PIN_DT);
    digitalWrite(PIN_SCK, LOW); delayMicroseconds(1);
  }
  digitalWrite(PIN_SCK, HIGH); delayMicroseconds(1); digitalWrite(PIN_SCK, LOW);   // pulse 25 = gain 128
  portEXIT_CRITICAL(&hxMux);
  if (v & 0x800000) v |= 0xFF000000;
  out = v;
  return !(v == 0 || v == -1);
}
bool hxAverage(int n, long &out) {
  long long sum = 0; int got = 0;
  for (int i = 0; i < n; i++) { long v; if (hxRead(v)) { sum += v; got++; } }
  if (!got) return false;
  out = sum / got; return true;
}
void doTare() {
  long v;
  if (hxAverage(20, v)) { offset = v; Serial.printf(">> ตั้งศูนย์แล้ว (offset %ld)\n", offset); }
  else Serial.println(">> ตั้งศูนย์ไม่ได้: HX711 ไม่ตอบ เช็คสาย DT/SCK/VCC");
}

// ---------- task 1: sensors ----------
void senseTask(void *) {
  uint32_t seq = 0;
  for (;;) {
    bool irq = ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(1000)) > 0;
    if (irq) vTaskDelay(pdMS_TO_TICKS(40));
    if (reqTare) { reqTare = false; doTare(); }
    if (reqReset) { reqReset = false; factor = 0; prefs.remove("factor"); Serial.println(">> ล้าง calibrate แล้ว"); }
    if (reqCal > 0) {
      long v; if (hxAverage(20, v)) { factor = (v - offset) / reqCal; prefs.putFloat("factor", factor); Serial.printf(">> calibrate แล้ว factor %.2f counts/g\n", factor); }
      reqCal = 0;
    }
    Reading r; r.seq = ++seq; r.present = fruitPresent();
    if (SIMULATE_WEIGHT) r.grams = r.present ? 250 + random(0, 2000) / 10.0f : 0;
    else { long v = 0; r.grams = (hxAverage(5, v) && factor != 0) ? (v - offset) / factor : 0; }
    if (xQueueSend(qOut, &r, 0) != pdTRUE) { Reading old; xQueueReceive(qOut, &old, 0); xQueueSend(qOut, &r, 0); }
    Serial.printf("read #%lu  %.1f g  fruit=%d  queue=%u  %s\n", (unsigned long)r.seq, r.grams, r.present,
                  uxQueueMessagesWaiting(qOut), mqttUp ? "MQTT ok" : "MQTT --");
  }
}

// ---------- task 3: servo 360° แบบจับเวลา ----------
const int SPEED_US = 150;                            // ห่างจากค่าหยุดเท่านี้ = ความเร็วที่ใช้ (ช้า แม่นกว่า)
void spin(int towardRest, uint32_t ms) {             // หมุนตามเวลา หยุดกลางทางถ้ากดปุ่มหยุด
  if (!servo.attached()) servo.attach(PIN_SERVO, 500, 2400);
  servo.writeMicroseconds(stopUs + (towardRest ? SPEED_US : -SPEED_US) * dirSign);
  uint32_t t0 = millis();
  while (millis() - t0 < ms) { if (stopped && !towardRest) break; vTaskDelay(pdMS_TO_TICKS(5)); }
  servo.writeMicroseconds(stopUs); vTaskDelay(pdMS_TO_TICKS(60));
  servo.detach();                                    // ไม่มีสัญญาณ = หยุดนิ่ง ไม่ไหลช้าๆ
}
void goHome() {                                      // หมุนเข้าหาจุดชนนานพอให้ชนแน่ๆ
  uint32_t ms = max(900.0f, 180 * msPerDeg * 1.3f);
  spin(1, ms); servoOn = false;
}
void servoTask(void *) {
  goHome();
  for (;;) {
    int deg;
    if (xQueueReceive(qServo, &deg, portMAX_DELAY) != pdTRUE) continue;
    if (deg == PARK || stopped) { if (servoOn || deg == PARK) goHome(); continue; }
    deg = constrain(deg, 0, REST_DEG);
    if (servoOn) goHome();                           // ตั้งศูนย์ใหม่ทุกครั้งก่อนชี้
    if (REST_DEG - deg > 0) { spin(0, (REST_DEG - deg) * msPerDeg); servoOn = true; }
    if (stopped) goHome();
    Serial.printf("servo -> %d°\n", deg);
  }
}
void moveServo(int deg) { if (!stopped) xQueueSend(qServo, &deg, 0); }
void parkServo() { int p = PARK; servoOn = false; xQueueSend(qServo, &p, 0); }
void event(const char *e) { char b[48]; snprintf(b, sizeof b, "{\"evt\":\"%s\"}", e); mqtt.publish("fg/evt/A", b); Serial.println(b); }

void onMsg(char *topic, byte *payload, unsigned int len) {
  char s[24]; len = min(len, (unsigned int)sizeof(s) - 1); memcpy(s, payload, len); s[len] = 0;
  lastPi = millis();
  if (!strcmp(topic, "fg/ack/A")) ackedSeq = strtoul(s, nullptr, 10);
  else if (!strcmp(topic, "fg/cmd/A") && s[0] == 'S') moveServo(atoi(s + 2));
}

void wifiDiag() {                                   // พิมพ์ว่าเห็น hotspot ไหม และสัญญาณแรงแค่ไหน
  int n = WiFi.scanNetworks();
  bool seen = false;
  for (int i = 0; i < n; i++) if (WiFi.SSID(i) == WIFI_SSID) { seen = true; Serial.printf("  เห็น \"%s\" สัญญาณ %d dBm ช่อง %d\n", WIFI_SSID, WiFi.RSSI(i), WiFi.channel(i)); }
  if (!seen) Serial.printf("  ไม่เห็น \"%s\" (เห็นทั้งหมด %d เครือข่าย) -> hotspot ปิด/เป็น 5 GHz/อยู่ไกลเกินไป\n", WIFI_SSID, n);
}

// ---------- task 2: network ----------
void netTask(void *) {
  uint32_t tTry = 0;
  int stopIdle = digitalRead(PIN_STOP), stopLast = stopIdle; uint32_t stopT = 0;
  for (;;) {
    if (WiFi.status() != WL_CONNECTED) {
      if (millis() - tTry > 15000) { tTry = millis(); Serial.printf("WiFi: กำลังต่อ \"%s\" (status %d)\n", WIFI_SSID, WiFi.status()); WiFi.disconnect(); wifiDiag(); WiFi.begin(WIFI_SSID, WIFI_PASS); }
    } else if (!mqtt.connected()) {
      if (millis() - tTry > 2000) {
        tTry = millis();
        if (mqtt.connect("fg-node-a")) {
          mqtt.subscribe("fg/ack/A", 1); mqtt.subscribe("fg/cmd/A", 1);
          Serial.printf("MQTT ok (broker %s, IP %s)\n", BROKER_IP, WiFi.localIP().toString().c_str());
        } else Serial.printf("MQTT ต่อ %s ไม่ได้ (rc=%d) เช็ค BROKER_IP และ mosquitto บน Pi\n", BROKER_IP, mqtt.state());
      }
    } else {
      mqtt.loop();
      Reading r;
      if (xQueuePeek(qOut, &r, 0) == pdTRUE) {                  // ยังไม่ลบออกจาก queue จนกว่าจะได้ ACK
        bool ok = false;
        for (uint8_t t = 0; t < 3 && !ok; t++) {
          char b[160];
          snprintf(b, sizeof b, "{\"n\":\"A\",\"seq\":%lu,\"a\":%.1f,\"b\":0,\"c\":0,\"p\":%u,\"cal\":%u,\"rtt\":%u,\"try\":%u}",
                   (unsigned long)r.seq, r.grams, r.present, (unsigned)(factor != 0), lastRtt, t);
          uint32_t t0 = millis();
          mqtt.publish("fg/node/A", b);
          while (millis() - t0 < 300) {
            mqtt.loop();
            if (ackedSeq == r.seq) { ok = true; lastRtt = millis() - t0; break; }
            vTaskDelay(1);
          }
        }
        if (ok) xQueueReceive(qOut, &r, 0);
        else { Serial.printf("no ACK for #%lu -> เก็บไว้ส่งใหม่\n", (unsigned long)r.seq); vTaskDelay(pdMS_TO_TICKS(1000)); }
      }
    }
    // M7: stop button (debounce 300 ms) + timeout when Pi is silent
    int b = digitalRead(PIN_STOP);
    if (b != stopLast && millis() - stopT > 300) {
      stopT = millis();
      if (b != stopIdle) { stopped = !stopped; if (stopped) parkServo(); if (mqtt.connected()) event(stopped ? "stop" : "resume"); }
    }
    stopLast = b;
    if (servoOn && millis() - lastPi > PI_TIMEOUT_MS) { parkServo(); Serial.println("Pi เงียบเกิน 15 s -> เข็มกลับที่พัก (M7)"); if (mqtt.connected()) event("timeout"); }
    mqttUp = mqtt.connected();
    vTaskDelay(pdMS_TO_TICKS(5));
  }
}

void setup() {
  Serial.begin(115200);
  delay(400);
  Serial.println("\n=== Node A (WiFi/MQTT) ===");
  pinMode(PIN_SCK, OUTPUT); digitalWrite(PIN_SCK, LOW);
  pinMode(PIN_DT, INPUT_PULLUP);
  pinMode(PIN_IR, INPUT_PULLUP);
  pinMode(PIN_STOP, INPUT_PULLUP);
  prefs.begin("nodea", false);
  factor = prefs.getFloat("factor", 0);
  if (factor < 20 || factor > 5000) { if (factor != 0) Serial.println("factor เก่าผิดปกติ -> ล้างทิ้ง"); factor = 0; }
  doTare();
  Serial.println(factor ? "พร้อมชั่ง" : "ยังไม่ calibrate: วางของที่รู้น้ำหนัก แล้วพิมพ์น้ำหนักเป็นกรัม เช่น 250");

  ESP32PWM::allocateTimer(0);
  servo.setPeriodHertz(50);
  stopUs = prefs.getInt("stopUs", 1500); msPerDeg = prefs.getFloat("msDeg", 3.0f); dirSign = prefs.getInt("dir", 1);
  Serial.printf("servo 360: stop %d us, %.2f ms/deg, dir %d\n", stopUs, msPerDeg, dirSign);

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(BROKER_IP, 1883);
  mqtt.setCallback(onMsg);
  mqtt.setKeepAlive(10);
  mqtt.setSocketTimeout(2);

  qOut = xQueueCreate(64, sizeof(Reading));
  qServo = xQueueCreate(4, sizeof(int));
  xTaskCreatePinnedToCore(senseTask, "sense", 4096, nullptr, 2, &hSense, 1);
  xTaskCreatePinnedToCore(netTask, "net", 8192, nullptr, 3, nullptr, 0);
  xTaskCreatePinnedToCore(servoTask, "servo", 3072, nullptr, 2, nullptr, 1);
  attachInterrupt(digitalPinToInterrupt(PIN_IR), onIR, CHANGE);
}

void loop() {
  if (Serial.available()) {
    String s = Serial.readStringUntil('\n'); s.trim();
    if (s == "t") reqTare = true;
    else if (s == "r") reqReset = true;
    else if (s == "h") parkServo();
    else if (s == "d") { dirSign = -dirSign; prefs.putInt("dir", dirSign); Serial.printf(">> กลับทิศ servo (dir %d)\n", dirSign); }
    else if (s.startsWith("p")) { lastPi = millis(); moveServo(s.substring(1).toInt()); }
    else if (s.startsWith("k")) { msPerDeg = s.substring(1).toFloat(); prefs.putFloat("msDeg", msPerDeg); Serial.printf(">> %.2f ms ต่อองศา\n", msPerDeg); }
    else if (s.startsWith("u")) { stopUs = s.substring(1).toInt(); prefs.putInt("stopUs", stopUs); Serial.printf(">> ค่าหยุด %d us\n", stopUs); }
    else if (s.toFloat() > 0) reqCal = s.toFloat();
  }
  vTaskDelay(pdMS_TO_TICKS(50));
}