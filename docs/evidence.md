# Evidence สำหรับ self-assessment (ข้อ 16–60) — ทีม 3colors

อ้างอิงไฟล์:บรรทัด ใน repo https://github.com/UpDowLR/3color_embed (commit ล่าสุดบน `main`)
ช่อง **[เวลาในวิดีโอ]** / **[ค่าวัด]** ให้เติมหลังอัดวิดีโอและดึง log จาก Pi

> คะแนนที่ "ขอ" ด้านล่างคือข้อเสนอ ตรวจกับของจริงที่เดโมได้ก่อนกรอก ถ้าตอนพรีเซนต์ทำไม่ได้ให้ลดลง

## 4.1 Minimum requirements

| ข้อ | สถานะ | หลักฐาน |
|---|---|---|
| M1 ≥5 ชนิด, node ≥2, gateway ≥2 | ผ่าน | Node A: HX711/load cell + KY-032 (`node_a/node_a/src/main.cpp:3-4`) · Gateway: webcam + TCS34725 (`gateway/sensors.py:20-40,69-93`) · Node B: HC-SR04 (`node_b/src/main.cpp:3-4,25-35`) = 5 ชนิด |
| M2 actuator | ผ่าน | SG90 360° หมุนเข็มชี้ถัง ตามคำสั่ง AI (`node_a/node_a/src/main.cpp:104-130`, `gateway/gateway.py:200`) |
| M3 node → gateway | ผ่าน | WiFi/MQTT `fg/node/A`, `fg/node/B` (`node_a/node_a/src/main.cpp:171-174`, `node_b/src/main.cpp:90-93`) |
| M4 AI closed loop | ผ่าน | Random Forest (`gateway/sensors.py:95-110`) → `send("S <มุม>")` สั่ง servo (`gateway/gateway.py:197-200`) |
| M5 cloud + dashboard | ผ่าน | NETPIE shadow `@shadow/data/update` (`gateway/gateway.py:94-103,291-309`) + NETPIE dashboard **[ภาพ/เวลาในวิดีโอ]** |
| M6 notification | ผ่าน | Discord webhook (`gateway/gateway.py:45-51`): ลูกสุก/AI ไม่แน่ใจ 218-221, ถังเต็ม 234-236, ปุ่มหยุด 275-278, node เงียบ 298-300, เน็ตกลับมา 79-81 |
| M7 safety | ผ่าน | ปุ่มหยุด + debounce (`node_a/node_a/src/main.cpp:185-191`), หยุดกลางทาง (110), timeout 15 s ถ้า Pi เงียบ → เข็มกลับที่พัก (192) · ไม่มีไฟ 220 V / ของเหลว |
| M8 Git ทุกคน | ผ่าน (เช็ค) | `git log` มี commit จาก Zouya, anupatcu111, Tonkaw — **สมาชิกที่ยังไม่มี commit ต้อง commit ส่วนของตัวเอง** |

## II. Architecture & Scalability (ขอ 5/5)
- Architecture & data flow (2): diagram + ตาราง topic ใน `README.md`; real-time บน gateway: ตัดสินเกรดทันทีที่น้ำหนักนิ่ง 3 ค่า (`gateway/gateway.py:241-247`)
- Scalability (3 = node จริง 2 ตัวพร้อมกัน): `n` = node ID ทุกข้อความ, gateway แยกสถิติต่อ node (`gateway/gateway.py:118-147,170,223-226`), dashboard แสดง `node_a_online`/`node_b_online`, `pdr_a`/`pdr_b` (294-297) · รองรับ node จำลองเพิ่ม `SIM_NODES` (172-174,285-290) **[เวลาในวิดีโอที่ A+B ออนไลน์พร้อมกัน]**

## II′. Embedded Engineering Depth (ขอ 10/10 = 5 ข้อ)
| ข้อ | หลักฐาน | อธิบายสั้น (ใช้ตอบ Q&A) |
|---|---|---|
| E1 RTOS | `node_a/node_a/src/main.cpp:225-229` | 3 task: `net` prio 3 core 0 (ต้องตอบ ACK/คำสั่งให้ทัน), `sense` prio 2 core 1, `servo` prio 2 core 1 · `qOut` (64) sense→net, `qServo` (4) net→servo, task notify จาก ISR |
| E2 ISR | `main.cpp:50,87-88,230` | KY-032 CHANGE → `onIR()` ใน IRAM แค่ `vTaskNotifyGiveFromISR` → senseTask ตื่นทันที (deferred) ไม่ poll |
| E4 Reliable | node: `main.cpp:167-183` (peek ไม่ลบจนได้ ACK, retry 3 ครั้ง × 300 ms), `node_b/src/main.cpp:15-17,65-70,85-98` (ring buffer 32) · gateway: ACK ทุกแพ็กเก็ต + ตัดซ้ำด้วย seq (`gateway/gateway.py:128-144,158-159`), NETPIE หลุด → `queue.jsonl` แล้ว `flush()` ตอนต่อได้ (94-114) | |
| E5 Security | `gateway/gateway.py:64-71` (`tls_set()` ตรวจ cert, port 1884, token/secret), secret อยู่ใน `config.py`/`secrets.h` ที่ `.gitignore` (`.gitignore:3,8`) | ลิงก์ node–gateway ไม่เข้ารหัส (spec บอกเป็น optional) |
| E8 Driver | HX711 bit-bang 24+1 clock, critical section กัน SCK ค้าง >60 µs (`main.cpp:54-76`) · TCS34725 เขียน register เอง ATIME/gain/enable (`gateway/sensors.py:20-40`) | |

ไม่ได้ทำ: E3 (low power), E6 (OTA), E7 (on-device AI — โมเดลรันบน Pi)

## III. Implementation
| หัวข้อ | ขอ | หลักฐาน |
|---|---|---|
| Functionality | **[ ]**/8 | feature: ชั่ง, ตรวจผลไม้, AI 3 เกรด + failsafe สี + "รอตรวจ", เข็มชี้, ระดับถัง, NETPIE, Discord, ปุ่มหยุด **[เวลาในวิดีโอแต่ละ feature]** |
| Field testing | **[ ]**/3 | 2 = รันต่อเนื่อง ≥24 h (`logs/summary.txt` uptime) · 3 = ทดสอบกับผู้ใช้จริง/ร้าน **[ระบุ]** |
| Robustness | **[ ]**/3 | reconnect WiFi/MQTT เอง (`node_a/.../main.cpp:154-163`, `node_b/src/main.cpp:72-83`), NETPIE reconnect (`gateway/gateway.py:70`), seq reset ตอน node รีบูต (132-133) |
| Build quality | **[ ]**/3 | รูปกล่อง/หน้าปัด |
| UX | **[ ]**/3 | dashboard NETPIE + ข้อความ Discord มี emoji/ตัวเลข |

## IV. Testing & Analysis — ดู `docs/` และรายงานบทที่ 5
ตัวชี้วัด (ต้องใช้ค่าจริงจาก Pi):
1. Packet delivery rate ต่อ node — `logs/summary.txt` (got/lost/dup), `logs/packets.csv`
2. End-to-end latency node → ACK (`rtt` ใน packets.csv) และ ตรวจเจอ → สั่ง servo (`detect_to_servo_ms` ใน grades.csv), NETPIE publish→PUBACK (summary.txt)
3. AI accuracy leave-one-mango-out — `gateway/train_report.txt`
4. Uptime — `logs/summary.txt`
5. (ถ้ามี) ความแม่นน้ำหนักเทียบตาชั่งดิจิทัล
รายงานแบบ mean / min / max เพื่อเอาคะแนนข้อ "repeated with variation"
