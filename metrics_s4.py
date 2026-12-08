"""คำนวณ metrics ส่วน 4 ของ report จาก log จริงใน data/

  python metrics_s4.py [--data data] [--out out] [--outage-s 10] [--seeds 20]

อ่าน:  data/packets.csv  data/grades.csv  data/data.csv
เขียน: out/section4.md  out/*.png

หลักการ (ตรงกับ gateway.py / train.py):
- PDR นับจาก seq แบบเดียวกับ NodeStat ใน gateway.py: seq ลดลงเกิน 50 = node รีบูต (เริ่มช่วงใหม่),
  seq กระโดด = แพ็กเก็ตหาย  PDR = got / (got + lost)
  แยกช่องว่างเป็น 2 แบบด้วยเวลาระหว่างแพ็กเก็ต: ถ้าห่างเกิน --outage-s วินาที ถือว่าเป็นช่วงที่ระบบไม่ทำงาน
  (gateway ปิด / WiFi หลุด) ไม่ใช่การหายระหว่างทำงานปกติ รายงานทั้ง 2 ตัวเลข
- packets.csv ถูกเขียน "หลัง" ตัดแพ็กเก็ตซ้ำแล้ว จึงนับ dup จากไฟล์นี้ไม่ได้
- RTT = ค่า rtt ที่ node วัดเอง (publish -> ได้ ACK กลับ, ms) ซึ่งเป็นของแพ็กเก็ตก่อนหน้า
  ค่า 0 = แพ็กเก็ตแรกหลังบูต (ยังไม่มีค่า) จึงตัดทิ้ง  node รอ ACK สูงสุด 300 ms ค่าจึงไม่เกิน 300
  (คอลัมน์ชื่อ espnow_rtt_ms เป็นชื่อเก่า ข้อมูลจริงคือ MQTT ACK RTT)
- latency = detect_to_servo_ms ใน grades.csv (ตรวจเจอ -> ตัดเกรดและส่งคำสั่ง)
- LOMO: RandomForest 200 ต้น, class_weight=balanced, random_state=1 เหมือน train.py
  เทียบ 7 ฟีเจอร์ (มี c) กับ 6 ฟีเจอร์ (ไม่มี c) และรันซ้ำหลาย seed เพื่อดูความนิ่ง
"""
import argparse
import os
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix

FEATURES = ["h", "s", "v", "dark", "rg", "bg", "c"]       # ตรงกับ sensors.py
LABELS = ["raw", "semi", "ripe"]
BKK = timezone(timedelta(hours=7))

# palette (light mode) จาก dataviz reference: slot 1 blue, slot 2 orange
C1, C2 = "#257de0", "#f47230"
INK, INK2, GRID = "#191919", "#666666", "#e5e5e5"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "figure.dpi": 150, "savefig.bbox": "tight",
})


def ts(t):
    return datetime.fromtimestamp(t, BKK).strftime("%d/%m %H:%M:%S")


# ---------------- PDR ----------------
def pdr(p, outage_s):
    res, gaps = {}, []
    for n, g in p.groupby("node", sort=True):   # ลำดับในไฟล์ = ลำดับที่ gateway รับจริง (t ซ้ำกันได้ตอน flush)
        seq, t = g.seq.to_numpy(), g.t.to_numpy()
        got, lost_run, lost_out, resets = len(seq), 0, 0, 0
        for i in range(1, len(seq)):
            ds, dt = seq[i] - seq[i - 1], t[i] - t[i - 1]
            if ds <= 0:
                if seq[i] < seq[i - 1] - 50:
                    resets += 1
                    continue
                # ซ้ำ/ย้อนลำดับเล็กน้อย: gateway ตัดทิ้งก่อน log ไม่ควรเจอ
            elif ds > 1:
                kind = "outage" if dt > outage_s else "running"
                if kind == "outage":
                    lost_out += ds - 1
                else:
                    lost_run += ds - 1
                gaps.append(dict(node=n, at=ts(t[i]), seq_from=int(seq[i - 1]), seq_to=int(seq[i]),
                                 missing=int(ds - 1), dt_s=round(float(dt), 1), kind=kind))
        span_h = (t[-1] - t[0]) / 3600
        res[n] = dict(got=got, lost_running=lost_run, lost_outage=lost_out, resets=resets,
                      pdr_all=got / (got + lost_run + lost_out),
                      pdr_running=got / (got + lost_run),
                      first=ts(t[0]), last=ts(t[-1]), span_h=span_h,
                      median_interval_s=float(np.median(np.diff(t))))
    return res, pd.DataFrame(gaps)


# ---------------- LOMO ----------------
def lomo(df, feats, seed=1):
    X, y, ids = df[feats].to_numpy(float), df.label.to_numpy(str), df.mango_id.to_numpy(str)
    pred = np.empty(len(y), dtype=object)
    for m in sorted(set(ids)):
        te = ids == m
        clf = RandomForestClassifier(n_estimators=200, random_state=seed, class_weight="balanced")
        clf.fit(X[~te], y[~te])
        pred[te] = clf.predict(X[te])
    pred = pred.astype(str)
    per_mango = {m: float((pred[ids == m] == y[ids == m]).mean()) for m in sorted(set(ids))}
    return accuracy_score(y, pred), confusion_matrix(y, pred, labels=LABELS), per_mango


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="out")
    ap.add_argument("--outage-s", type=float, default=10.0,
                    help="ช่องว่างเวลาเกินกี่วินาทีถือเป็นช่วงระบบไม่ทำงาน")
    ap.add_argument("--seeds", type=int, default=20, help="จำนวน seed ที่ใช้ดูความนิ่งของ accuracy")
    ap.add_argument("--grades-before", default="20261208-221500",
                    help="ใช้เฉพาะแถว grades.csv ที่ time < ค่านี้ (หลัง 22:15 = ถ่ายวิดีโอเดโม ไม่นับ)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    p = pd.read_csv(os.path.join(a.data, "packets.csv"))
    gr = pd.read_csv(os.path.join(a.data, "grades.csv"), dtype={"time": str})
    gr = gr[gr.time < a.grades_before]                  # ตัดแถววิดีโอเดโมออก
    ds = pd.read_csv(os.path.join(a.data, "data.csv"))
    n_sim = int(p.simulated.sum())
    p = p[p.simulated == 0]

    # ---- PDR
    pr, gaps = pdr(p, a.outage_s)

    # ---- RTT
    rtt = {n: g.espnow_rtt_ms[g.espnow_rtt_ms > 0].to_numpy() for n, g in p.groupby("node")}
    rtt_zero = {n: int((g.espnow_rtt_ms == 0).sum()) for n, g in p.groupby("node")}
    retries = {n: int(g.retries.max()) for n, g in p.groupby("node")}

    # ---- latency
    lat = gr.detect_to_servo_ms.dropna().to_numpy(float)

    # ---- LOMO
    f_no_c = [f for f in FEATURES if f != "c"]
    acc_c, cm_c, pm_c = lomo(ds, FEATURES)
    acc_n, cm_n, pm_n = lomo(ds, f_no_c)
    seeds = range(a.seeds)
    sweep_c = np.array([lomo(ds, FEATURES, s)[0] for s in seeds])
    sweep_n = np.array([lomo(ds, f_no_c, s)[0] for s in seeds])
    clf = RandomForestClassifier(n_estimators=200, random_state=1, class_weight="balanced")
    clf.fit(ds[FEATURES].to_numpy(float), ds.label)
    imp = sorted(zip(FEATURES, clf.feature_importances_), key=lambda t: -t[1])
    c_by_label = ds.groupby("label").c.agg(["mean", "std", "min", "max"]).reindex(LABELS)

    nodes = sorted(pr)

    # ================= figures =================
    # 1) PDR
    fig, ax = plt.subplots(figsize=(6, 3.2))
    x = np.arange(len(nodes))
    w = 0.36
    v_run = [pr[n]["pdr_running"] * 100 for n in nodes]
    v_all = [pr[n]["pdr_all"] * 100 for n in nodes]
    b1 = ax.bar(x - w / 2 - 0.01, v_run, w, color=C1, label=f"While running (gaps ≤ {a.outage_s:g} s)")
    b2 = ax.bar(x + w / 2 + 0.01, v_all, w, color=C2, label="All gaps incl. outages")
    for bars in (b1, b2):
        for r in bars:
            ax.text(r.get_x() + r.get_width() / 2, r.get_height() + 1.5, f"{r.get_height():.2f}%",
                    ha="center", va="bottom", fontsize=9, color=INK)
    ax.set_xticks(x, [f"Node {n}" for n in nodes])
    ax.set_ylim(0, 115)
    ax.set_ylabel("PDR (%)")
    ax.set_title("Packet delivery ratio per node (from seq gaps)", loc="left", fontsize=11)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, fontsize=9)
    ax.grid(axis="x", visible=False)
    fig.savefig(os.path.join(a.out, "fig_pdr.png"))
    plt.close(fig)

    # 2) RTT histogram (small multiples, one per node)
    fig, axs = plt.subplots(1, len(nodes), figsize=(8, 3), sharey=False)
    axs = np.atleast_1d(axs)
    bins = np.arange(0, 310, 10)
    for ax, n, col in zip(axs, nodes, (C1, C2)):
        v = rtt[n]
        ax.hist(v, bins=bins, color=col, edgecolor="white", linewidth=1)
        ax.axvline(np.median(v), color=INK, lw=1, ls="--")
        ax.text(np.median(v) + 6, ax.get_ylim()[1] * 0.9, f"median {np.median(v):.0f} ms",
                fontsize=8.5, color=INK)
        ax.set_title(f"Node {n}  (n = {len(v):,})", loc="left", fontsize=10)
        ax.set_xlabel("MQTT publish → ACK RTT (ms)")
        ax.set_yscale("log")
        ax.grid(axis="x", visible=False)
    axs[0].set_ylabel("packets (log scale)")
    fig.suptitle("RTT distribution (node-measured, ACK timeout 300 ms)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "fig_rtt.png"))
    plt.close(fig)

    # 3) LOMO accuracy with/without c, seed spread
    fig, ax = plt.subplots(figsize=(5.5, 3.2))
    names = ["7 features\n(with c)", "6 features\n(without c)"]
    sw = [sweep_c, sweep_n]
    for i, (s, col) in enumerate(zip(sw, (C1, C2))):
        ax.bar(i, s.mean(), 0.5, color=col, alpha=0.9)
        jitter = (np.random.default_rng(0).random(len(s)) - 0.5) * 0.25
        ax.scatter(i + jitter, s, s=18, color="white", edgecolor=INK, linewidth=0.8, zorder=3)
        ax.text(i, s.max() + 0.04, f"mean {s.mean():.3f}\n(seed 1: {[acc_c, acc_n][i]:.3f})",
                ha="center", va="bottom", fontsize=8.5, color=INK, bbox=dict(fc="white", ec="none", pad=1), zorder=4)
    ax.axhline(1 / 3, color=INK2, lw=1, ls=":")
    ax.text(1.45, 1 / 3 + 0.01, "chance (1/3)", fontsize=8, color=INK2, ha="right", va="bottom")
    ax.set_xticks([0, 1], names)
    ax.set_ylim(0, 1)
    ax.set_ylabel("LOMO accuracy (24 images)")
    ax.set_title(f"Leave-one-mango-out accuracy, {a.seeds} RF seeds (dots)", loc="left", fontsize=11)
    ax.grid(axis="x", visible=False)
    fig.savefig(os.path.join(a.out, "fig_lomo_accuracy.png"))
    plt.close(fig)

    # 4) confusion matrices
    fig, axs = plt.subplots(1, 2, figsize=(7.5, 3.3))
    for ax, cm, t in zip(axs, (cm_c, cm_n), (f"With c  (acc {acc_c:.3f})", f"Without c  (acc {acc_n:.3f})")):
        ax.imshow(cm, cmap="Blues", vmin=0, vmax=8)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, cm[i, j], ha="center", va="center", fontsize=11,
                        color="white" if cm[i, j] >= 5 else INK)
        ax.set_xticks(range(3), LABELS)
        ax.set_yticks(range(3), LABELS)
        ax.set_xlabel("predicted")
        ax.grid(False)
        ax.set_title(t, loc="left", fontsize=10)
        for s in ax.spines.values():
            s.set_visible(False)
    axs[0].set_ylabel("true")
    fig.suptitle("LOMO confusion matrix (RF seed 1, same as train.py)", x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "fig_confusion.png"))
    plt.close(fig)

    # ================= markdown =================
    L = []
    L.append("## 4. ผลการทดสอบและ metrics\n")
    L.append(f"> ตัวเลขทั้งหมดคำนวณด้วย `metrics_s4.py` จาก `packets.csv` ({len(p):,} แถวจริง, "
             f"simulated {n_sim} แถว), `grades.csv` ({len(gr)} แถว) และ `data.csv` ({len(ds)} แถว) "
             f"สร้างเมื่อ {datetime.now(BKK):%d/%m/%Y %H:%M}\n")

    L.append("### 4.1 Packet Delivery Ratio (PDR)\n")
    L.append("นับจาก `seq` แบบเดียวกับ `NodeStat` ใน `gateway.py` (seq ลดลงเกิน 50 = node รีบูต เริ่มนับใหม่) "
             f"แยกแพ็กเก็ตที่หายระหว่างระบบทำงาน (ห่างกัน ≤ {a.outage_s:g} s) ออกจากช่วงที่ระบบไม่ทำงาน "
             "(gateway ปิดหรือเครือข่ายหลุดนานกว่านั้น)\n")
    L.append("| Node | ช่วงข้อมูล | ได้รับ | หาย (ระหว่างทำงาน) | หาย (ช่วง outage) | รีบูต | PDR ระหว่างทำงาน | PDR รวม outage |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for n in nodes:
        r = pr[n]
        L.append(f"| {n} | {r['first']} – {r['last']} ({r['span_h']:.1f} h) | {r['got']:,} | {r['lost_running']:,} | "
                 f"{r['lost_outage']:,} | {r['resets']} | **{r['pdr_running']:.2%}** | {r['pdr_all']:.2%} |")
    L.append("\n![PDR](fig_pdr.png)\n")
    if len(gaps):
        L.append("ช่องว่างของ seq ที่เจอทั้งหมด:\n")
        L.append("| Node | เวลา | seq | หาย | เวลาห่าง (s) | ประเภท |")
        L.append("|---|---|---|---:|---:|---|")
        for g in gaps.itertuples():
            L.append(f"| {g.node} | {g.at} | {g.seq_from} → {g.seq_to} | {g.missing:,} | {g.dt_s:,} | "
                     f"{'ระหว่างทำงาน' if g.kind == 'running' else 'outage'} |")
        L.append("")
    L.append("หมายเหตุ: `packets.csv` ถูกเขียนหลัง gateway ตัดแพ็กเก็ตซ้ำแล้ว จึงนับจำนวนแพ็กเก็ตซ้ำจากไฟล์นี้ไม่ได้ "
             "และคอลัมน์ `retries` เป็น 0 ทุกแถว\n")

    L.append("### 4.2 Round-trip time (MQTT publish → ACK)\n")
    L.append("node วัดเองจากตอน publish ถึงตอนได้ `fg/ack/<id>` กลับมา (timeout 300 ms) ตัดค่า 0 "
             "ซึ่งเป็นแพ็กเก็ตแรกหลังบูตที่ยังไม่มีค่าออก\n")
    L.append("| Node | n | mean | median | p95 | min | max | SD |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for n in nodes:
        v = rtt[n]
        L.append(f"| {n} | {len(v):,} | {v.mean():.1f} | {np.median(v):.0f} | {np.percentile(v, 95):.0f} | "
                 f"{v.min()} | {v.max()} | {v.std(ddof=1):.1f} |")
    L.append(f"\n(หน่วย ms · ตัดค่า 0 ออก: " + ", ".join(f"{n} {rtt_zero[n]} แถว" for n in nodes) + ")\n")
    L.append("![RTT](fig_rtt.png)\n")

    L.append("### 4.3 Latency ตั้งแต่ตรวจเจอจนตัดเกรด\n")
    if len(lat):
        L.append(f"จาก `grades.csv` คอลัมน์ `detect_to_servo_ms` มีข้อมูล **{len(lat)} ครั้ง**: "
                 + (f"{lat[0]:.0f} ms" if len(lat) == 1 else
                    f"mean {lat.mean():.0f} ms, min {lat.min():.0f}, max {lat.max():.0f}") + "\n")
        L.append("| เวลา | label | method | rf_conf | grams | latency (ms) |")
        L.append("|---|---|---|---:|---:|---:|")
        for r in gr.itertuples():
            L.append(f"| {r.time} | {r.label if isinstance(r.label, str) else '(ว่าง)'} | {r.method} | "
                     f"{r.rf_conf} | {r.grams} | {r.detect_to_servo_ms} |")
        L.append("")
        if len(lat) < 5:
            L.append(f"มีตัวอย่างแค่ {len(lat)} ครั้ง จึงยังสรุปเป็นค่าเฉลี่ยของระบบไม่ได้\n")

    L.append("### 4.4 ความแม่นยำของโมเดล (leave-one-mango-out)\n")
    L.append(f"ข้อมูล {len(ds)} ภาพ จากมะม่วง {ds.mango_id.nunique()} ลูก "
             f"({', '.join(f'{k} {v}' for k, v in ds.label.value_counts().reindex(LABELS).items())} ภาพ) "
             "ใช้ Random Forest 200 ต้น แบบเดียวกับ `train.py` และเอาลูกออกทีละลูก\n")
    L.append(f"| ชุดฟีเจอร์ | accuracy (seed 1) | mean ± SD ({a.seeds} seeds) | min – max | ลูกที่ทายถูกเกินครึ่ง |")
    L.append("|---|---:|---:|---:|---:|")
    for name, acc, s, pm in (("7 ฟีเจอร์ (มี c)", acc_c, sweep_c, pm_c), ("6 ฟีเจอร์ (ไม่มี c)", acc_n, sweep_n, pm_n)):
        L.append(f"| {name} | **{acc:.3f}** | {s.mean():.3f} ± {s.std(ddof=1):.3f} | {s.min():.3f} – {s.max():.3f} | "
                 f"{sum(v > 0.5 for v in pm.values())}/{len(pm)} |")
    L.append(f"\nระดับเดาสุ่ม (3 คลาสเท่ากัน) = 0.333\n")
    rep = os.path.join(a.data, "train_report.txt")
    if os.path.exists(rep):
        import re, sklearn
        m = re.search(r":\s*([0-9.]+)", open(rep, encoding="utf-8").read().splitlines()[1])
        if m and abs(float(m.group(1)) - acc_c) > 1e-9:
            L.append(f"> ⚠️ `train_report.txt` (ที่สร้างบน Pi) ได้ {float(m.group(1)):.3f} แต่การรันซ้ำด้วย `data.csv` ชุดเดียวกัน "
                     f"บนโน้ตบุ๊ก (scikit-learn {sklearn.__version__}) ได้ {acc_c:.3f} ทั้งจากสคริปต์นี้และจาก `train.py` ต้นฉบับ "
                     "ข้อมูลแค่ 24 แถว ผลของ Random Forest จึงเปลี่ยนตามเวอร์ชันไลบรารีและ seed ได้มาก "
                     "สรุปที่ไม่เปลี่ยน: ทุกกรณีไม่สูงกว่าระดับเดาสุ่ม\n")
    L.append("![LOMO accuracy](fig_lomo_accuracy.png)\n")
    L.append("Confusion matrix (แถว = ค่าจริง, คอลัมน์ = ที่ทาย, ลำดับ raw / semi / ripe):\n")
    for name, cm in (("มี c", cm_c), ("ไม่มี c", cm_n)):
        L.append(f"**{name}**\n")
        L.append("| จริง \\ ทาย | raw | semi | ripe |")
        L.append("|---|---:|---:|---:|")
        for lab, row in zip(LABELS, cm):
            L.append(f"| {lab} | " + " | ".join(str(v) for v in row) + " |")
        L.append("")
    L.append("![Confusion](fig_confusion.png)\n")
    L.append("ผลต่อลูก (สัดส่วนภาพที่ทายถูก, seed 1):\n")
    L.append("| ลูก | label | มี c | ไม่มี c |")
    L.append("|---|---|---:|---:|")
    lab_of = ds.groupby("mango_id").label.first()
    for m in sorted(pm_c):
        L.append(f"| {m} | {lab_of[m]} | {pm_c[m]:.2f} | {pm_n[m]:.2f} |")
    L.append("\nFeature importance (โมเดลที่เทรนด้วยทุกภาพ): " + ", ".join(f"{k} {v:.2f}" for k, v in imp) + "\n")
    L.append("ค่า `c` (ช่อง Clear ของ TCS34725) แยกตามคลาส:\n")
    L.append("| label | mean | SD | min | max |")
    L.append("|---|---:|---:|---:|---:|")
    for lab, r in c_by_label.iterrows():
        L.append(f"| {lab} | {r['mean']:.1f} | {r['std']:.1f} | {r['min']:.0f} | {r['max']:.0f} |")
    L.append("")

    md = "\n".join(L)
    open(os.path.join(a.out, "section4.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
