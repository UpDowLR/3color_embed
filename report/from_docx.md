# เนื้อหาที่ดึงจาก docx เพื่อใช้ใน รายงานหลัก

ดึงมาจาก `docs/report/build_report.js` ซึ่งเป็นตัวที่ใช้สร้าง `docs/report/report_3colors.docx` (commit c4f9146) ข้อความคัดมาตามต้นฉบับ
ส่วน `[[...]]` คือช่องที่ต้นฉบับยังไม่ได้เติม ส่วนที่เป็น ⚠️ คือหมายเหตุที่เพิ่มเอง ไม่ได้อยู่ในต้นฉบับ

---

## 1.3 ขอบเขต

> ระบบคัดทีละลูกบนแท่นชั่งในกล่องที่ควบคุมแสง ใช้กับมะม่วงพันธุ์ [[ระบุพันธุ์]] เท่านั้น ไม่ได้ตรวจรสชาติหรือความหวานภายใน และไม่มีสายพานลำเลียงอัตโนมัติ (ผู้ใช้วางและย้ายผลไม้ลงถังเองตามที่เข็มชี้)

⚠️ ต้องแก้ก่อนใช้: "ตามที่เข็มชี้" ไม่ตรงกับตอนนี้แล้ว เพราะ servo ไม่ได้ใช้ชี้ถัง แต่ใช้เป็นตัวแสดงผล (หมุนเมื่อสุก ส่ายเมื่อ unsure) ผู้ใช้ดูเกรดจาก gateway / dashboard / Discord แทน และยังต้องเติมพันธุ์มะม่วง

---

## งานที่เกี่ยวข้อง (แถว NIR และ TOMRA)

| ระบบ | วิธีทำงาน | ข้อเด่น / ข้อจำกัดเมื่อเทียบกับงานนี้ |
|---|---|---|
| เครื่องวัด NIR แบบมือถือ เช่น Felix F-750 [1] | สเปกตรัมใกล้อินฟราเรดประเมิน dry matter / Brix แบบไม่ทำลาย | แม่นยำเรื่องคุณภาพภายใน แต่ราคาสูง วัดทีละจุด ไม่บอกถังปลายทาง ไม่มีระบบแจ้งเตือน |
| เครื่องคัดเชิงแสงในโรงคัดบรรจุ เช่น TOMRA [2] | กล้องหลายตัวบนสายพาน + ซอฟต์แวร์จำแนก | ปริมาณงานสูงมาก แต่ใหญ่และแพงเกินผู้ขายรายย่อย |

อ้างอิงที่ใช้กับ 2 แถวนี้ (จากส่วนอ้างอิงของ docx):

- [1] Felix Instruments, "F-750 Produce Quality Meter." https://felixinstruments.com
- [2] TOMRA Food, "Sorting solutions for fresh produce." https://www.tomra.com/food

---

## แผนทดสอบ T1–T11 (ฉบับเต็มตามต้นฉบับ)

| ID | กรณี | ขั้นตอน | ผล |
|---|---|---|---|
| T1 | ปกติ: คัด 3 เกรด | วางลูกดิบ / กึ่งสุก / สุก อย่างละ [[n]] ครั้ง | [[เข็มชี้ถูก x/n]] |
| T2 | ขอบ: แท่นว่าง / ของเบา < 50 g | วางของเบาหรือไม่วาง | [[ไม่ตัดสิน ✓/✗]] |
| T3 | ขอบ: น้ำหนักไม่นิ่ง | ยังจับลูกไว้ขณะวาง | [[รอจนนิ่ง 3 ค่า]] |
| T4 | ขอบ: AI ไม่แน่ใจ | วางลูกสีก้ำกึ่ง / ของที่ไม่ใช่มะม่วง | [[เข็มชี้รอตรวจ + Discord]] |
| T5 | ขอบ: ถังเต็ม | เติมของในถังจนระดับ ≥ 90% | [[Discord ภายใน ... s]] |
| T6 | ล้มเหลว: กดปุ่มหยุดขณะเข็มหมุน | กดปุ่มระหว่างหมุน | [[หยุดทันที + กลับที่พัก]] |
| T7 | ล้มเหลว: Pi หยุดทำงาน | หยุด gateway.py ขณะเข็มชี้อยู่ | [[เข็มกลับที่พักใน 15 s]] |
| T8 | ล้มเหลว: WiFi หลุด | ปิด hotspot [[30]] s แล้วเปิด | [[node ต่อใหม่เอง, ข้อมูลใน buffer ส่งครบ, lost = ...]] |
| T9 | ล้มเหลว: อินเทอร์เน็ตหลุด | ตัดเน็ตของ hotspot [[60]] s | [[queue.jsonl ส่งตามครบ + Discord]] |
| T10 | ล้มเหลว: ไฟดับ node | ถอดไฟ Node A / B แล้วเสียบใหม่ | [[กลับมาทำงานเอง, gateway รีเซ็ต seq]] |
| T11 | ล้มเหลว: ถอดเซนเซอร์ | ถอด HX711 / HC-SR04 | [[อ่านได้ 0, ระบบไม่ค้าง]] |

⚠️ ฉบับที่ปรับให้ตรงกับฮาร์ดแวร์ตอนนี้อยู่ที่ `tests/checklist.md`

---

## การเปลี่ยนแปลงจาก proposal

**ในต้นฉบับยังไม่มีเนื้อหาจริง** มีแค่ช่องว่างที่ใส่ตัวอย่างไว้ (บรรทัด 150):

> การเปลี่ยนจาก proposal: [[เช่น เปลี่ยน servo MG996R เป็น SG90 360° เพราะ ...; ตัด BH1750 แล้วใช้ช่อง Clear ของ TCS34725 วัดแสงแทน เพราะ ...; เปลี่ยนลิงก์ node–gateway จาก ESP-NOW เป็น WiFi/MQTT เพราะ ...]]

⚠️ ทั้ง 3 ข้อในวงเล็บเป็นแค่ตัวอย่าง ยังไม่ได้ยืนยันว่าตรงกับ proposal และยังไม่มีเหตุผลประกอบ ที่พอมีหลักฐานแล้วคือ
- ESP-NOW → WiFi/MQTT: repo เก่า `proj_embeded_G39` ใช้ ESP-NOW และคอลัมน์ใน `packets.csv` ยังชื่อ `espnow_rtt_ms`
- MG996R → SG90 360°: บันทึกโปรเจกต์บอกว่า MG996R จ่ายไฟไม่พอ

ส่วนเรื่อง BH1750 ต้องเปิด proposal ดูเอง

---

## Library ที่ใช้

**ตามที่เขียนไว้ใน docx (ส่วนที่ 6):**

> PubSubClient, ESP32Servo, paho-mqtt, OpenCV, scikit-learn, NumPy, smbus2, requests

**เทียบกับ dependency ที่ประกาศไว้ในไฟล์จริงของ repo:**

| ส่วน | Library | ที่มา | มีใน docx |
|---|---|---|---|
| Node A | PubSubClient ^2.8 (knolleary) | `node_a/node_a/platformio.ini` | ✓ |
| Node A | ESP32Servo ^3.0.5 (madhephaestus) | `node_a/node_a/platformio.ini` | ✓ |
| Node B | PubSubClient ^2.8 (knolleary) | `node_b/platformio.ini` | ✓ |
| Gateway | paho-mqtt 2.1.0 | `gateway/requirements.txt` | ✓ |
| Gateway | opencv-python-headless | `gateway/requirements.txt` | ✓ (เขียนว่า OpenCV) |
| Gateway | scikit-learn | `gateway/requirements.txt` | ✓ |
| Gateway | joblib | `gateway/requirements.txt` | ✗ **ขาด** |
| Gateway | numpy | `gateway/requirements.txt` | ✓ |
| Gateway | smbus2 | `gateway/requirements.txt` | ✓ |
| Gateway | requests | `gateway/requirements.txt` | ✓ |

ส่วนที่ไม่ต้องติดตั้งแยก: ESP32 Arduino core (WiFi, Preferences, FreeRTOS) และ Python standard library (csv, json, threading, queue)
