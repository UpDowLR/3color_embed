"""เทรน Random Forest จาก data.csv

วัดผลแบบ leave-one-mango-out (แบ่งตามลูก ไม่แบ่งตามแถว)
เพราะถ้ารูปลูกเดียวกันอยู่ทั้ง train และ test ตัวเลขจะสูงเกินจริง
  python train.py
ผลลัพธ์: model.joblib (เทรนด้วยข้อมูลทั้งหมดหลังวัดผลแล้ว) + train_report.txt (ตัวเลขใส่รายงาน)
"""
import csv
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

from sensors import FEATURES

rows = list(csv.DictReader(open("data.csv")))
X = np.array([[float(r[k]) for k in FEATURES] for r in rows])
y = np.array([r["label"] for r in rows])
ids = np.array([r["mango_id"] for r in rows])

# Leave-one-mango-out: เอาลูกออกทีละลูก เทรนด้วยลูกที่เหลือ แล้วทายลูกที่เอาออก
# เหมาะกับข้อมูลน้อย (เช่น 6 ลูก) เพราะทุกลูกได้เป็น test 1 รอบ และไม่มีลูกไหนอยู่ทั้ง train และ test
labels = sorted(set(str(v) for v in y))
pred = np.empty(len(y), dtype=object)
fold_lines = []
for m in sorted(set(ids)):
    te = ids == m
    clf = RandomForestClassifier(n_estimators=200, random_state=1, class_weight="balanced")
    clf.fit(X[~te], y[~te])
    pred[te] = clf.predict(X[te])
    fold_lines.append(f"  {m} (จริง {y[te][0]}): ทายถูก {int((pred[te] == y[te]).sum())}/{int(te.sum())} ภาพ")
pred = pred.astype(str)
y = y.astype(str)
per_mango = {m: (pred[ids == m] == y[ids == m]).mean() for m in set(ids)}
lines = [
    f"rows {len(y)}  mangoes {len(set(ids))}  method: leave-one-mango-out",
    f"accuracy ต่อภาพ (ทุกภาพทายโดยโมเดลที่ไม่เคยเห็นลูกนั้น): {accuracy_score(y, pred):.3f}",
    f"ลูกที่ทายถูกเกินครึ่ง: {sum(v > 0.5 for v in per_mango.values())}/{len(per_mango)}",
    "ต่อลูก:", *fold_lines,
    "confusion matrix (rows = true, cols = predicted) " + str(labels),
    str(confusion_matrix(y, pred, labels=labels)),
    classification_report(y, pred, zero_division=0),
]
clf = RandomForestClassifier(n_estimators=200, random_state=1, class_weight="balanced")
clf.fit(X, y)
lines.append("feature importance: " + ", ".join(f"{k} {v:.2f}" for k, v in sorted(zip(FEATURES, clf.feature_importances_), key=lambda t: -t[1])))
print("\n".join(lines))
open("train_report.txt", "w").write("\n".join(lines))

clf.fit(X, y)          # โมเดลที่ใช้จริง = เทรนด้วยทุกลูก
centroids = {str(l): X[y == l][:, 4:6].mean(axis=0).tolist() for l in set(y)}   # failsafe จาก TCS34725
joblib.dump({"rf": clf, "centroids": centroids}, "model.joblib")
print("saved model.joblib")
