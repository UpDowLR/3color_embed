"""กล้อง + TCS34725 + คิด feature ให้ AI  (ใช้ร่วมกันทั้ง collect.py, train.py, gateway.py)

feature 7 ตัว (ไม่ใช้น้ำหนัก):
  h, s, v  = ค่าเฉลี่ย Hue / Saturation / Value ของผิวมะม่วงทั้งลูก (จากกล้อง)
  dark     = สัดส่วนพิกเซลมืดบนลูก (จุดช้ำ / จุดดำ)
  rg, bg   = R/G และ B/G จาก TCS34725
  c        = ความสว่างรวม (clear) จาก TCS34725
model.joblib = {"rf": RandomForest, "centroids": ค่าเฉลี่ย R/G, B/G ของแต่ละเกรด (ใช้ตอน AI ไม่มั่นใจ)}
"""
import os
import time

import cv2
import numpy as np

FEATURES = ["h", "s", "v", "dark", "rg", "bg", "c"]
LABELS = {"raw": "ดิบ", "semi": "กึ่งสุก", "ripe": "สุก"}


class TCS34725:
    """driver สั้นๆ ผ่าน smbus2 (ไม่ต้องลง adafruit-blinka)"""
    ADDR, CMD = 0x29, 0x80

    def __init__(self, bus=1):
        from smbus2 import SMBus
        self.b = SMBus(bus)
        chip = self.b.read_byte_data(self.ADDR, self.CMD | 0x12)
        if chip not in (0x44, 0x4D):
            raise RuntimeError(f"TCS34725 not found (id=0x{chip:02x})")
        self.b.write_byte_data(self.ADDR, self.CMD | 0x01, 0xD5)  # ATIME ~101 ms
        self.b.write_byte_data(self.ADDR, self.CMD | 0x0F, 0x01)  # gain 4x
        self.b.write_byte_data(self.ADDR, self.CMD | 0x00, 0x01)  # power on
        time.sleep(0.003)
        self.b.write_byte_data(self.ADDR, self.CMD | 0x00, 0x03)  # + ADC enable
        time.sleep(0.12)

    def read(self):
        d = self.b.read_i2c_block_data(self.ADDR, self.CMD | 0x20 | 0x14, 8)
        c, r, g, b = (d[i] | (d[i + 1] << 8) for i in range(0, 8, 2))
        return r, g, b, c


def fruit_mask(bgr):
    """หาตัวมะม่วง: พื้นกล่องดำ/ขาว สีจืด ส่วนมะม่วงมีสี -> เลือก S และ V สูง แล้วเติมรูให้เต็ม"""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 1] > 50) & (hsv[..., 2] > 60)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None, hsv
    c = max(cs, key=cv2.contourArea)
    if cv2.contourArea(c) < 2000:
        return None, hsv
    full = np.zeros_like(m)
    cv2.drawContours(full, [c], -1, 255, -1)
    return full, hsv


def image_features(bgr):
    m, hsv = fruit_mask(bgr)
    if m is None:
        return None
    on = m > 0
    px = hsv[on].astype(float)
    dark = float(((hsv[..., 2] < 90) & on).sum()) / on.sum()
    return [px[:, 0].mean(), px[:, 1].mean(), px[:, 2].mean(), dark]


class Station:
    def __init__(self, cam_index=0, i2c_bus=1, model_path="model.joblib"):
        self.cam = cv2.VideoCapture(cam_index)
        self.cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if not self.cam.isOpened():
            raise RuntimeError("เปิด webcam ไม่ได้ (ลอง CAM_INDEX = 1)")
        self.tcs = TCS34725(i2c_bus)
        self.model = None
        if os.path.exists(model_path):
            import joblib
            self.model = joblib.load(model_path)

    def measure(self):
        """คืน (feature 7 ตัว หรือ None, ภาพ)"""
        for _ in range(5):          # ทิ้งเฟรมเก่าใน buffer
            self.cam.read()
        ok, frame = self.cam.read()
        if not ok:
            return None, None
        img = image_features(frame)
        r, g, b, c = self.tcs.read()
        if img is None or g == 0:
            return None, frame
        return img + [r / g, b / g, float(c)], frame

    def predict(self, feats, min_conf=0.6):
        """คืน (เกรด หรือ None, ความมั่นใจ, วิธีที่ใช้)
        1) Random Forest  2) ถ้ามั่นใจต่ำ: ใช้สีจาก TCS34725 เทียบค่าเฉลี่ยแต่ละเกรด (failsafe ตาม proposal)
        3) ถ้ายังไม่ชัด: None -> เข็มชี้ "รอคนตรวจ" + แจ้ง Discord"""
        if self.model is None or feats is None:
            return None, 0.0, "none"
        rf = self.model["rf"]
        p = rf.predict_proba([feats])[0]
        i = int(np.argmax(p))
        if p[i] >= min_conf:
            return str(rf.classes_[i]), float(p[i]), "rf"
        x = np.array(feats[4:6])                       # R/G, B/G
        d = sorted((float(np.linalg.norm(x - np.array(c))), k) for k, c in self.model["centroids"].items())
        if len(d) > 1 and d[0][0] < 0.8 * d[1][0]:
            return d[0][1], float(p[i]), "color"
        return None, float(p[i]), "unsure"
