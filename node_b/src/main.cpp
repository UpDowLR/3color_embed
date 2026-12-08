// =====================================================================
// Node B (ถังรับ) - ESP32 #2   ส่งข้อมูลเข้า Pi ทาง WiFi/MQTT  (ตรง proposal: ultrasonic x2 วัดระดับถัง)
//   HC-SR04 #1 (ถังกึ่งสุก) : TRIG -> GPIO25, ECHO -> 1k -> GPIO34 (+2k ลง GND)
//   HC-SR04 #2 (ถังสุก)     : TRIG -> GPIO26, ECHO -> 1k -> GPIO35 (+2k ลง GND)
//   VCC ทั้งสองตัว -> VIN (5 V), GND -> GND
// ทุก 2 s วัดระยะ -> เก็บลง buffer -> ส่ง MQTT แล้วรอ ACK จาก Pi (fg/ack/B) ส่งซ้ำ 3 ครั้ง
// ไม่ได้ ACK หรือ WiFi หลุด = ค้างใน buffer (32 ชุด) แล้วส่งตามทีหลัง (store-and-forward)
// =====================================================================
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include "secrets.h"

const int TRIG1 = 25, ECHO1 = 34, TRIG2 = 26, ECHO2 = 35;
struct Reading { uint32_t seq; float d1, d2; };
const int BUF = 32;
Reading buf[BUF]; int head = 0, count = 0;     // ring buffer
uint32_t seq = 0, tRead = 0, tTry = 0;
volatile uint32_t ackedSeq = 0;
uint16_t lastRtt = 0;

WiFiClient net;
PubSubClient mqtt(net);

const float MIN_CM = 2.0f;     // HC-SR04 วัดได้ต่ำสุด ~2 cm ต่ำกว่านี้ = สัญญาณรบกวน
const float MAX_CM = 30.0f;    // กล่องสูง ~20 cm ไกลกว่านี้ = echo หลง
const int SAMPLES = 5;         // วัดต่อรอบ
const int SAMPLE_GAP_MS = 60;  // เว้นให้ echo รอบก่อนจางหาย (datasheet แนะนำ >= 60 ms)
const int MIN_VALID = 3;       // ต้องเหลือค่าที่ใช้ได้อย่างน้อยเท่านี้ถึงจะเชื่อ
const int MAX_MISS = 5;        // อ่านไม่ได้ติดกันครบ 5 รอบ (~10 s) -> ส่ง 0 ให้ gateway รู้ว่าเซนเซอร์หลุด

// วัด 5 ครั้ง เก็บเฉพาะค่า 2–30 cm ถ้าเหลือ >= 3 ค่าคืน median ไม่งั้นคืน -1
float readCm(int trig, int echo) {
  float v[SAMPLES]; int n = 0;
  for (int i = 0; i < SAMPLES; i++) {
    if (i) delay(SAMPLE_GAP_MS);
    digitalWrite(trig, LOW); delayMicroseconds(2);
    digitalWrite(trig, HIGH); delayMicroseconds(10); digitalWrite(trig, LOW);
    unsigned long us = pulseIn(echo, HIGH, 30000);
    float cm = us / 58.0f;
#ifdef SONAR_DEBUG                                     // build ด้วย -D SONAR_DEBUG เพื่อดูค่าดิบ
    Serial.printf("  raw %d[%d] us=%lu cm=%.1f\n", trig, i, us, cm);
#endif
    if (us && cm >= MIN_CM && cm <= MAX_CM) {
      int j = n++;                                     // insertion sort
      while (j > 0 && v[j - 1] > cm) { v[j] = v[j - 1]; j--; }
      v[j] = cm;
    }
  }
  if (n < MIN_VALID) return -1;
  return (n % 2) ? v[n / 2] : (v[n / 2 - 1] + v[n / 2]) / 2;   // n = 4 -> เฉลี่ย 2 ค่ากลาง
}

// ค่าที่ส่งจริง: อ่านได้ -> median ใหม่ · อ่านไม่ได้ -> ค่าที่ใช้ได้ล่าสุด · อ่านไม่ได้ติดกันครบ MAX_MISS รอบ -> 0
struct Sonar { int trig, echo; float last; int miss; };
Sonar sonar[2] = {{TRIG1, ECHO1, 0, 0}, {TRIG2, ECHO2, 0, 0}};

float sendCm(Sonar &u) {
  float cm = readCm(u.trig, u.echo);
  if (cm > 0) { u.last = cm; u.miss = 0; return cm; }
  u.miss++;
  return u.miss >= MAX_MISS ? 0 : u.last;  // ยังไม่เคยอ่านได้เลย (last = 0) ก็ส่ง 0
}

void onMsg(char *topic, byte *payload, unsigned int len) {
  char s[16]; len = min(len, (unsigned int)sizeof(s) - 1); memcpy(s, payload, len); s[len] = 0;
  ackedSeq = strtoul(s, nullptr, 10);
}

void wifiDiag() {                                   // พิมพ์ว่าเห็น hotspot ไหม และสัญญาณแรงแค่ไหน
  int n = WiFi.scanNetworks();
  bool seen = false;
  for (int i = 0; i < n; i++) if (WiFi.SSID(i) == WIFI_SSID) { seen = true; Serial.printf("  เห็น \"%s\" สัญญาณ %d dBm ช่อง %d\n", WIFI_SSID, WiFi.RSSI(i), WiFi.channel(i)); }
  if (!seen) Serial.printf("  ไม่เห็น \"%s\" (เห็นทั้งหมด %d เครือข่าย) -> hotspot ปิด/เป็น 5 GHz/อยู่ไกลเกินไป\n", WIFI_SSID, n);
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n=== Node B (ถังรับ, WiFi/MQTT) ===");
  pinMode(TRIG1, OUTPUT); pinMode(TRIG2, OUTPUT);
  pinMode(ECHO1, INPUT); pinMode(ECHO2, INPUT);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  mqtt.setServer(BROKER_IP, 1883);
  mqtt.setCallback(onMsg);
  mqtt.setKeepAlive(10);
  mqtt.setSocketTimeout(2);
}

void loop() {
  if (millis() - tRead > 2000) {                    // วัดทุก 2 s แม้เน็ตหลุด
    tRead = millis();
    float d1 = sendCm(sonar[0]), d2 = sendCm(sonar[1]);
    Reading r = {++seq, d1, d2};
    buf[(head + count) % BUF] = r;
    if (count < BUF) count++; else head = (head + 1) % BUF;   // เต็ม -> ทิ้งอันเก่าสุด
    Serial.printf("#%lu  ถัง1 %.1f cm (miss %d)  ถัง2 %.1f cm (miss %d)  buffer=%d  %s\n", (unsigned long)r.seq,
                  r.d1, sonar[0].miss, r.d2, sonar[1].miss, count, mqtt.connected() ? "MQTT ok" : "MQTT --");
  }
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - tTry > 15000) { tTry = millis(); Serial.printf("WiFi: กำลังต่อ \"%s\" (status %d)\n", WIFI_SSID, WiFi.status()); WiFi.disconnect(); wifiDiag(); WiFi.begin(WIFI_SSID, WIFI_PASS); }
    return;
  }
  if (!mqtt.connected()) {
    if (millis() - tTry > 2000) {
      tTry = millis();
      if (mqtt.connect("fg-node-b")) { mqtt.subscribe("fg/ack/B", 1); Serial.printf("MQTT ok (IP %s)\n", WiFi.localIP().toString().c_str()); }
      else Serial.printf("MQTT ต่อ %s ไม่ได้ (rc=%d)\n", BROKER_IP, mqtt.state());
    }
    return;
  }
  mqtt.loop();
  if (count) {
    Reading &r = buf[head];
    bool ok = false;
    for (uint8_t t = 0; t < 3 && !ok; t++) {
      char b[160];
      snprintf(b, sizeof b, "{\"n\":\"B\",\"seq\":%lu,\"a\":%.1f,\"b\":%.1f,\"c\":0,\"p\":1,\"cal\":1,\"rtt\":%u,\"try\":%u}",
               (unsigned long)r.seq, r.d1, r.d2, lastRtt, t);
      uint32_t t0 = millis();
      mqtt.publish("fg/node/B", b);
      while (millis() - t0 < 300) { mqtt.loop(); if (ackedSeq == r.seq) { ok = true; lastRtt = millis() - t0; break; } delay(1); }
    }
    if (ok) { head = (head + 1) % BUF; count--; }
    else { Serial.printf("no ACK for #%lu -> เก็บไว้ส่งใหม่\n", (unsigned long)r.seq); delay(1000); }
  }
}
