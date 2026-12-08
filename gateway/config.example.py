# คัดลอกเป็น config.py แล้วแก้ค่า (config.py อยู่ใน .gitignore ห้าม commit)
BROKER_HOST = "localhost"         # mosquitto บน Pi เอง (Node A, B ต่อเข้ามาที่ IP ของ Pi)
CAM_INDEX = 0                     # webcam ตัวแรก
I2C_BUS = 1                       # TCS34725 ที่ขา 3/5 ของ Pi

NETPIE_CLIENT_ID = "ใส่ Client ID"
NETPIE_TOKEN = "ใส่ Token"
NETPIE_SECRET = "ใส่ Secret"
NETPIE_HOST = "mqtt.netpie.io"
NETPIE_TLS_PORT = 8883            # MQTT over TLS (E5)

DISCORD_WEBHOOK = "https://discord.com/api/webhooks/..."

# มุม servo ของเข็มชี้ (องศา) ปรับให้ตรงกับหน้าปัดจริง  rest = พัก / รอคนตรวจ (ช่องสีเทา)
ANGLE = {"raw": 140, "semi": 90, "ripe": 40, "rest": 170}   # หน้าปัดซ้ายไปขวา: ดิบ กึ่งสุก สุก

# HC-SR04 สองตัวเหนือถัง (ต่อที่ Node A หรือ Node B) (ถัง 1 = กึ่งสุก (กลาง), ถัง 2 = สุก (ขวา))  วัดระยะจริงแล้วแก้
BIN_EMPTY_CM = 20.0     # ระยะจากเซนเซอร์ถึงก้นถังตอนถังว่าง
BIN_FULL_CM = 6.0       # ระยะตอนผลไม้เต็มถัง
BIN_ALERT_PCT = 90      # เต็มเกินนี้ -> Discord
MIN_GRAMS = 50          # น้อยกว่านี้ถือว่าแท่นว่าง
STABLE_N = 5            # น้ำหนักต้องนิ่ง (ต่างกัน < 5 g) กี่ค่าติดกันก่อนถ่ายภาพ ~0.5 s/ค่า กันภาพติดมือ
MIN_CONF = 0.60         # RF มั่นใจต่ำกว่านี้ -> ใช้สีจาก TCS34725 ตัดสิน -> ยังไม่ชัด = รอคนตรวจ + Discord
BINS_ON_NODE_A = False  # HC-SR04 อยู่ที่ Node B
REAL_NODE_B = True      # Node B ตัวจริง (WiFi/MQTT)
SIM_NODES = False       # จำลอง node เพิ่ม (C และ B ถ้าไม่มีตัวจริง) เพื่อทดสอบ Scalability
