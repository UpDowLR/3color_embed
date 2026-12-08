# ตารางการต่อขา (ใช้วางในส่วน 3.3–3.4 ของ รายงานหลัก)

ค่าเหล่านี้ตรงกับ firmware ที่แฟลชอยู่บนบอร์ดเมื่อ 8 ธ.ค. 2026 21:2x (`node_a/node_a/src/main.cpp`, `node_b/src/main.cpp`)

| บอร์ด | อุปกรณ์ | ขา ESP32 | หมายเหตุ |
|---|---|---|---|
| Node A | HX711 (load cell 1 kg) | DT → **GPIO25**, SCK → **GPIO26** | driver bit-bang เขียนเอง (E8) |
| Node A | KY-032 IR | OUT → GPIO23 | interrupt → task notify (E2) · ตอนนี้ bypass ที่ gateway |
| Node A | SG90 360° (ธงสุกพร้อมขาย) | สัญญาณ → GPIO18 | ไฟเลี้ยงจาก VIN (5 V) |
| Node A | KY-004 ปุ่มหยุด | S → GPIO19 | INPUT_PULLUP, debounce 300 ms (M7) |
| Node B | HC-SR04 #1 | TRIG → GPIO25, ECHO → 1k/2k → GPIO34 | ECHO 5 V แบ่งแรงดันเหลือ ~3.3 V |
| Node B | HC-SR04 #2 | TRIG → GPIO26, ECHO → 1k/2k → GPIO35 | เซนเซอร์ตัวนี้ไม่ได้ echo เลย (ดู 4.6) |
