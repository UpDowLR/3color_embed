# Fruit Ripeness Grader (ทีม 3colors) — ESP32 x2 + Raspberry Pi 5

เครื่องคัดเกรดความสุกมะม่วง (ดิบ / กึ่งสุก / สุก) วางมะม่วงบนแท่นชั่ง → Pi ถ่ายภาพ + อ่านเซนเซอร์สี → Random Forest ตัดสิน →
Node A หมุนเข็มชี้ถังที่ต้องใส่ · Node B วัดระดับถัง · ข้อมูลขึ้น NETPIE (TLS) · แจ้งเตือนทาง Discord

```
Node A (ESP32 #1: HX711+load cell, KY-032, SG90 360° เข็มชี้, ปุ่มหยุด) ──WiFi/MQTT──┐
                                                                          ├──> Pi 5 gateway (mosquitto + webcam + TCS34725 + AI) ──MQTT/TLS 8883──> NETPIE (dashboard)
Node B (ESP32 #2: HC-SR04 x2 เหนือถัง) ──────────────────────WiFi/MQTT──┘                                                       └──HTTPS──> Discord webhook
```
ทุกเครื่องต่อ hotspot เดียวกัน (2.4 GHz) · node ส่งข้อมูล → Pi ตอบ ACK → ไม่ได้ ACK ค้างใน queue ส่งใหม่ (E4)

| โฟลเดอร์ | ลงที่ไหน |
|---|---|
| `node_a/node_a/` | ESP32 #1 (PlatformIO: คัดลอก `include/secrets.example.h` เป็น `include/secrets.h` ก่อน) |
| `node_b/` | ESP32 #2 (เหมือนกัน) |
| `gateway/` | Raspberry Pi 5 (คัดลอก `config.example.py` เป็น `config.py`) |
| `docs/` | evidence สำหรับ self-assessment, script วิดีโอ |

## อุปกรณ์ (M1, M2)
| บอร์ด | เซนเซอร์ (ชนิด) | actuator |
|---|---|---|
| Node A | HX711 + load cell 1 kg (น้ำหนัก), KY-032 IR obstacle (มีผลไม้บนแท่น) | SG90 360° continuous servo หมุนเข็มชี้ถัง |
| Node B | HC-SR04 x2 (ระดับถังกึ่งสุก / ถังสุก) | – |
| Pi 5 gateway | USB webcam (ภาพผิว), TCS34725 (สี RGB + clear) | – |

รวม 5 ชนิด: node ละ ≥2 (Node A 2, gateway 2) + Node B อีก 1

### การต่อขา (ESP32)
| บอร์ด | อุปกรณ์ | ขา |
|---|---|---|
| Node A | HX711 | DT → GPIO25, SCK → GPIO26 |
| Node A | KY-032 IR (interrupt) | OUT → GPIO23 |
| Node A | SG90 360° servo | สัญญาณ → GPIO18 (ไฟเลี้ยงจาก VIN) |
| Node A | KY-004 ปุ่มหยุด | S → GPIO19 (INPUT_PULLUP) |
| Node B | HC-SR04 #1 | TRIG → GPIO25, ECHO → แบ่งแรงดัน → GPIO34 |
| Node B | HC-SR04 #2 | TRIG → GPIO26, ECHO → แบ่งแรงดัน → GPIO35 |

## Topic MQTT (LAN broker บน Pi)
| topic | ทิศทาง | เนื้อหา |
|---|---|---|
| `fg/node/A`, `fg/node/B` | node → Pi | `{"n","seq","a","b","c","p","cal","rtt","try"}` |
| `fg/ack/A`, `fg/ack/B` | Pi → node | เลข seq ที่ได้รับ |
| `fg/cmd/A` | Pi → Node A | `S <องศา>` หมุนเข็ม, `H` heartbeat ทุก 2 s |
| `fg/evt/A` | Node A → Pi | `{"evt":"stop"\|"resume"\|"timeout"}` |

ความหมาย field: `n` = node ID, `seq` = เลขลำดับ (ตัดซ้ำ/นับหาย), `a` = กรัม (A) หรือระยะถัง 1 cm (B), `b` = ระยะถัง 2 cm (B),
`p` = มีผลไม้บนแท่น, `cal` = calibrate แล้ว, `rtt` = เวลา ส่ง→ACK ของแพ็กเก็ตก่อนหน้า (ms), `try` = ส่งซ้ำครั้งที่

NETPIE: publish `@shadow/data/update` → `{"data":{grade, conf, method, weight_a, bin_semi, bin_ripe, node_a_online, pdr_a, ...}}`

## Pi 5
```bash
# 1) MQTT broker บน Pi
sudo apt install -y mosquitto mosquitto-clients python3-venv i2c-tools v4l-utils
printf "listener 1883 0.0.0.0\nallow_anonymous true\n" | sudo tee /etc/mosquitto/conf.d/fruit.conf
sudo systemctl restart mosquitto
hostname -I                     # IP ตัวแรก -> ใส่ BROKER_IP ใน secrets.h ของทั้งสอง node
mosquitto_sub -h localhost -t 'fg/#' -v     # ดูข้อมูลที่ node ส่งมา (Ctrl+C ออก)

# 2) I2C (Raspberry Pi OS: sudo raspi-config nonint do_i2c 0 แล้วรีบูต)
i2cdetect -y 1                  # ต้องเห็น 29

# 3) gateway
cd gateway
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config.example.py config.py && nano config.py
python collect.py ; python train.py ; python gateway.py
```

## AI
feature: h, s, v, dark (กล้อง) + rg, bg, c (TCS34725) ไม่ใช้น้ำหนัก · เกรด raw / semi / ripe ·
วัดผลแบบ leave-one-mango-out · failsafe: RF < 60% → สีจาก TCS34725 → ยังไม่ชัด = เข็มชี้ "รอตรวจ" + Discord

## Embedded Engineering Depth
| ข้อ | อยู่ที่ไหน |
|---|---|
| E1 FreeRTOS 3 task + 2 queue | `node_a/node_a/src/main.cpp` senseTask / netTask / servoTask |
| E2 Interrupt (KY-032 ISR → task notify) | `node_a/node_a/src/main.cpp` `onIR()` |
| E4 ACK/retry + store-and-forward | node: queue/ring buffer รอ ACK · gateway: `queue.jsonl` ตอน NETPIE หลุด |
| E5 MQTT over TLS + ไม่มี secret ใน repo | `gateway/gateway.py` class `Netpie` (`tls_set()`, port 8883) |
| E8 driver เขียนเอง | HX711 bit-bang (`hxRead`), TCS34725 ระดับ register (`gateway/sensors.py`) |

## ตัวเลขสำหรับรายงาน
`gateway/logs/summary.txt` (uptime, PDR ต่อ node, MQTT latency), `logs/packets.csv` (rtt = node ส่ง → ได้ ACK จาก Pi),
`logs/grades.csv` (detect → servo ms), `train_report.txt` (accuracy leave-one-mango-out)

## เครื่องมือ AI ที่ใช้
ใช้ Claude (Anthropic) ช่วยเขียน/รีวิวโค้ดและเอกสาร — รายละเอียดว่าส่วนไหนอยู่ในรายงาน

## Library ที่ใช้
PubSubClient (knolleary), ESP32Servo (madhephaestus), paho-mqtt, OpenCV, scikit-learn, smbus2, requests
