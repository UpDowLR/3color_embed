# Fruit Ripeness Grader (team 3colors) - WiFi/MQTT version (ESP32 x2 + Pi 5)

```
Node A (ESP32 #1: HX711, KY-032, MG996R, ปุ่มหยุด) ──WiFi/MQTT──┐
                                                                ├──> Pi 5 (mosquitto + webcam + TCS34725 + AI) ──TLS 1884──> NETPIE / Discord
Node B (ESP32 #2: HC-SR04 x2 เหนือถัง) ─────────────WiFi/MQTT──┘
```
ทุกเครื่องต่อ hotspot เดียวกัน (2.4 GHz) · node ส่งข้อมูล -> Pi ตอบ ACK -> ไม่ได้ ACK ค้างใน queue ส่งใหม่ (E4)

| โฟลเดอร์ | ลงที่ไหน |
|---|---|
| `node_a/` | ESP32 #1 (PlatformIO: คัดลอก include/secrets.example.h เป็น include/secrets.h ก่อน) |
| `node_b/` | ESP32 #2 (เหมือนกัน) |
| `gateway/` | Raspberry Pi 5 |

## Topic MQTT
| topic | ทิศทาง | เนื้อหา |
|---|---|---|
| `fg/node/A`, `fg/node/B` | node -> Pi | `{"n","seq","a","b","p","rtt","try"}` |
| `fg/ack/A`, `fg/ack/B` | Pi -> node | เลข seq ที่ได้รับ |
| `fg/cmd/A` | Pi -> Node A | `S 90` หมุนเข็ม, `H` heartbeat ทุก 2 s |
| `fg/evt/A` | Node A -> Pi | `{"evt":"stop"|"resume"|"timeout"}` |

## Pi 5
```bash
# 1) MQTT broker บน Pi
sudo apt install -y mosquitto mosquitto-clients python3-venv i2c-tools v4l-utils
printf "listener 1883 0.0.0.0\nallow_anonymous true\n" | sudo tee /etc/mosquitto/conf.d/fruit.conf
sudo systemctl restart mosquitto
hostname -I                     # IP ตัวแรก -> ใส่ BROKER_IP ใน secrets.h ของทั้งสอง node
mosquitto_sub -h localhost -t 'fg/#' -v     # ดูข้อมูลที่ node ส่งมา (Ctrl+C ออก)

# 2) I2C (Raspberry Pi OS: sudo raspi-config nonint do_i2c 0 แล้วรีบูต)
#    Debian ล้วน: เพิ่ม dtparam=i2c_arm=on ใน /boot/firmware/config.txt, sudo modprobe i2c-dev, แล้วรีบูต
i2cdetect -y 1                  # ต้องเห็น 29

# 3) gateway
cd gateway
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config.example.py config.py && nano config.py
python collect.py ; python train.py ; python gateway.py
```

## AI
feature: h, s, v, dark (กล้อง) + rg, bg, c (TCS34725) ไม่ใช้น้ำหนัก · เกรด raw / semi / ripe
วัดผลแบบ leave-one-mango-out · failsafe: RF < 60% -> สีจาก TCS34725 -> ยังไม่ชัด = เข็มชี้ "รอตรวจ" + Discord

## ตัวเลขสำหรับรายงาน
`gateway/logs/summary.txt` (uptime, PDR ต่อ node, MQTT latency), `logs/packets.csv` (rtt = node ส่ง -> ได้ ACK จาก Pi), `logs/grades.csv`, `train_report.txt`
