"""เก็บ dataset: วางมะม่วงทีละลูกในกล่อง แล้วกด Enter ทีละมุม

  python collect.py
  - พิมพ์รหัสลูก + เกรด เช่น  m01 ripe   (เกรด: raw / semi / ripe)
  - หมุนลูกแล้วกด Enter = เก็บ 1 แถว (แนะนำ 6-8 มุมต่อลูก)
  - พิมพ์ n = เปลี่ยนลูก,  q = จบ
ผลลัพธ์: data.csv (+ รูปใน shots/ ไว้ใส่รายงาน)
"""
import csv
import os
import time

import cv2

import config
from sensors import FEATURES, LABELS, Station

st = Station(config.CAM_INDEX, config.I2C_BUS, model_path="__none__")
os.makedirs("shots", exist_ok=True)
new = not os.path.exists("data.csv")
f = open("data.csv", "a", newline="")
w = csv.writer(f)
if new:
    w.writerow(["mango_id", "label"] + FEATURES)

while True:
    s = input("\nรหัสลูก + เกรด (เช่น m01 ripe) หรือ q: ").split()
    if not s or s[0] == "q":
        break
    if len(s) != 2 or s[1] not in LABELS:
        print("พิมพ์แบบนี้: m01 raw | m03 semi | m05 ripe")
        continue
    mid, label = s
    n = 0
    while True:
        k = input(f"[{mid} {label}] หมุนลูกแล้วกด Enter (n = ลูกถัดไป): ").strip()
        if k == "n":
            break
        feats, frame = st.measure()
        if feats is None:
            print("  ไม่เจอมะม่วงในภาพ / TCS อ่านไม่ได้ ลองใหม่")
            continue
        w.writerow([mid, label] + [round(x, 4) for x in feats])
        f.flush()
        n += 1
        cv2.imwrite(f"shots/{mid}_{label}_{n}_{int(time.time())}.jpg", frame)
        print("  เก็บแล้ว", n, dict(zip(FEATURES, [round(x, 2) for x in feats])))
f.close()
print("บันทึกใน data.csv แล้ว")
