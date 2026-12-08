"""Gateway บน Raspberry Pi 5  -  รันตัวนี้ตัวเดียวตอนเดโม

  python gateway.py

ทำอะไร:
  1. รับข้อมูลจาก Node A (แท่นชั่ง) และ Node B (ถัง) ทาง WiFi/MQTT ผ่าน mosquitto บน Pi เอง
     ตอบ ACK ทุกแพ็กเก็ต (fg/ack/<node>), ตัดแพ็กเก็ตซ้ำ, นับแพ็กเก็ตหาย (PDR)
  2. มะม่วงวางนิ่ง (KY-032 เห็น + น้ำหนักนิ่ง) -> ถ่ายภาพ + อ่าน TCS34725 -> Random Forest
  3. สั่ง Node A หมุนเข็มชี้ถัง (fg/cmd/A)  AI ไม่มั่นใจ -> ใช้สีจาก TCS34725 -> ยังไม่ชัด = เข็มชี้ "รอคนตรวจ" + Discord
     แจ้ง Discord ด้วยเมื่อ: เจอลูกงอม, ถังเต็ม, node เงียบ, bridge หลุด, กดปุ่มหยุด, เน็ตกลับมาหลังหลุด
  4. ส่ง NETPIE ผ่าน MQTT over TLS พอร์ต 8883 (E5), เน็ตหลุด -> เก็บลง queue.jsonl แล้วส่งตามทีหลัง (E4)
  5. จด log ไว้ทำตัวเลขในรายงาน: logs/packets.csv, logs/grades.csv, logs/summary.txt
"""
import csv
import json
import os
import random
import threading
import time
from collections import deque

import cv2
import paho.mqtt.client as mqtt
import requests
import queue

import config
from sensors import LABELS, Station

os.makedirs("logs", exist_ok=True)
os.makedirs("shots", exist_ok=True)
T0 = time.time()


def log_row(name, row, header):
    path = f"logs/{name}.csv"
    new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(header)
        w.writerow(row)


def discord(msg):
    def go():
        try:
            requests.post(config.DISCORD_WEBHOOK, json={"content": msg}, timeout=5)
        except Exception as e:
            print("discord failed:", e)
    threading.Thread(target=go, daemon=True).start()


# ---------------- NETPIE (TLS + store-and-forward) ----------------
class Netpie:
    QFILE = "queue.jsonl"

    def __init__(self):
        self.ok = False
        self.down_at = None
        self.lock = threading.Lock()
        self.sent_at = {}
        self.pub_ms = deque(maxlen=200)
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=config.NETPIE_CLIENT_ID)
        c.username_pw_set(config.NETPIE_TOKEN, config.NETPIE_SECRET)
        c.tls_set()                                   # ใช้ CA ของระบบ ตรวจ cert ของ NETPIE
        c.on_connect = self.on_connect
        c.on_disconnect = self.on_disconnect
        c.on_publish = self.on_publish
        c.reconnect_delay_set(1, 30)
        c.connect_async(config.NETPIE_HOST, config.NETPIE_TLS_PORT, keepalive=30)
        c.loop_start()
        self.c = c

    def on_connect(self, c, u, flags, rc, props=None):
        self.ok = (rc == 0)
        print("NETPIE", "connected (TLS)" if self.ok else f"refused rc={rc}")
        if self.ok:
            if self.down_at:
                discord(f"🌐 อินเทอร์เน็ตหลุดไป {time.time() - self.down_at:.0f} วินาที กำลังส่งข้อมูลที่ค้างไว้")
                self.down_at = None
            threading.Thread(target=self.flush, daemon=True).start()

    def on_disconnect(self, c, u, flags, rc, props=None):
        self.ok = False
        self.down_at = self.down_at or time.time()
        print("NETPIE disconnected -> ข้อมูลจะเก็บลง queue.jsonl")

    def on_publish(self, c, u, mid, rc=None, props=None):
        t = self.sent_at.pop(mid, None)
        if t:
            self.pub_ms.append((time.time() - t) * 1000)

    def publish(self, data, keep=True):
        msg = json.dumps({"data": data}, ensure_ascii=False)
        if self.ok:
            info = self.c.publish("@shadow/data/update", msg, qos=1)
            if info.rc == mqtt.MQTT_ERR_SUCCESS:
                self.sent_at[info.mid] = time.time()
                return
        if keep:
            with self.lock, open(self.QFILE, "a") as f:
                f.write(msg + "\n")

    def flush(self):
        with self.lock:
            if not os.path.exists(self.QFILE):
                return
            lines = open(self.QFILE).read().splitlines()[-2000:]
            os.remove(self.QFILE)
        print(f"ส่งข้อมูลที่ค้างตอนเน็ตหลุด {len(lines)} ข้อความ")
        for m in lines:
            self.c.publish("@shadow/data/update", m, qos=1)
            time.sleep(0.05)


# ---------------- per-node stats (PDR) ----------------
class NodeStat:
    def __init__(self):
        self.last_seq = None
        self.got = 0
        self.lost = 0
        self.dup = 0
        self.last_rx = 0
        self.d = {}
        self.alerted = False
        self.rebooted = False

    def add(self, d):
        s = d["seq"]
        if self.last_seq is not None:
            if s <= self.last_seq:
                if s < self.last_seq - 50:        # node รีบูต seq เริ่มใหม่
                    self.last_seq = None
                    self.rebooted = True
                else:
                    self.dup += 1
                    return False
            else:
                self.lost += s - self.last_seq - 1
        self.last_seq = s
        self.got += 1
        self.last_rx = time.time()
        self.d = d
        self.alerted = False
        return True

    def pdr(self):
        return self.got / (self.got + self.lost) if self.got else 0.0


def main():
    inbox = queue.Queue()

    def lan_msg(c, u, msg):
        try:
            d = json.loads(msg.payload.decode())
        except ValueError:
            return
        if msg.topic.startswith("fg/node/") and "seq" in d:
            c.publish(f"fg/ack/{d['n']}", str(d["seq"]))      # ACK ทันที (E4) แม้เป็นแพ็กเก็ตซ้ำ
        inbox.put(d)

    lan = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fg-gateway")
    lan.on_connect = lambda c, u, f, rc, p=None: (c.subscribe([("fg/node/+", 1), ("fg/evt/+", 1)]), print("LAN broker connected"))
    lan.on_message = lan_msg
    lan.connect(config.BROKER_HOST, 1883, keepalive=10)
    lan.loop_start()
    st = Station(config.CAM_INDEX, config.I2C_BUS)
    print("model:", "loaded" if st.model else "ยังไม่มี model.joblib (รัน collect.py + train.py ก่อน)")
    net = Netpie()
    nodes = {"A": NodeStat(), "B": NodeStat()}
    sim = []
    if config.SIM_NODES:
        sim = ["C"] if config.REAL_NODE_B else ["B", "C"]
        nodes["C"] = NodeStat()
    counts = {"raw": 0, "semi": 0, "ripe": 0, "check": 0}
    bins = {"semi": 0.0, "ripe": 0.0}
    bin_alerted = {"semi": False, "ripe": False}
    stable_n = getattr(config, "STABLE_N", 5)          # น้ำหนักต้องนิ่งกี่ค่าติดกัน (~0.5 s/ค่า) ก่อนถ่ายภาพ
    weights = deque(maxlen=stable_n)
    graded = False
    stopped = False
    t_detect = None
    last = {"grade": "-", "conf": 0, "weight": 0, "method": "-"}
    t_hb = t_pub = t_sim = t_sum = 0
    sim_seq = {n: 0 for n in sim}

    def send(cmd):
        lan.publish("fg/cmd/A", cmd, qos=1)

    def level(cm):
        if cm <= 0:
            return 0.0
        span = config.BIN_EMPTY_CM - config.BIN_FULL_CM
        return round(max(0.0, min(100.0, (config.BIN_EMPTY_CM - cm) / span * 100)), 1)

    def grade(g):
        nonlocal graded
        feats, frame = st.measure()
        label, conf, how = st.predict(feats, config.MIN_CONF)
        target = label if label else "rest"
        send(f"S {config.ANGLE[target]}")
        t_done = time.time()
        graded = True
        counts[label if label else "check"] += 1
        name = LABELS[label] if label else "รอคนตรวจ"
        last.update(grade=name, conf=round(conf * 100), weight=round(g, 1), method=how)
        ts = time.strftime("%Y%m%d-%H%M%S")
        if frame is not None:
            cv2.imwrite(f"shots/run_{ts}_{label}.jpg", frame)
        decision_ms = (t_done - t_detect) * 1000 if t_detect else 0
        light = round(feats[6]) if feats else 0          # ช่อง Clear ของ TCS34725 = ความสว่างตอนสแกน
        log_row("grades", [ts, label, how, round(conf, 3), round(g, 1), light, round(decision_ms)],
                ["time", "label", "method", "rf_conf", "grams", "light_clear", "detect_to_servo_ms"])
        net.publish({"grade": name, "grade_code": {"raw": 0, "semi": 1, "ripe": 2, "rest": 3}[target],
                     "conf": last["conf"], "method": how, "weight": last["weight"],
                     "count_raw": counts["raw"], "count_semi": counts["semi"],
                     "count_ripe": counts["ripe"], "count_check": counts["check"]})
        print(f">> {name} ({how}) RF {conf:.0%}  {g:.0f} g  -> เข็ม {config.ANGLE[target]}°  ({decision_ms:.0f} ms)")
        if label is None:
            discord(f"🟡 AI และเซนเซอร์สีไม่แน่ใจ ({g:.0f} g) เข็มชี้ 'รอคนตรวจ' ให้พนักงานตัดสิน")
        elif label == "ripe":
            discord(f"🥭 มะม่วงสุกพร้อมขาย {g:.0f} g ({'AI' if how == 'rf' else 'เซนเซอร์สี'})")

    def set_stopped(v, why):
        nonlocal stopped
        if v != stopped:
            stopped = v
            print("ปุ่มหยุด:", "หยุด" if v else "ทำงานต่อ", f"({why})")
            discord("🛑 กดปุ่มหยุดฉุกเฉิน เข็มหยุดทำงาน" if v else "▶️ ปลดปุ่มหยุด ระบบทำงานต่อ")

    def on_node(d):
        nonlocal graded, t_detect
        n = d["n"]
        if n not in nodes or not nodes[n].add(d):
            return
        if n == "A":
            if "s" in d:                                  # firmware ใหม่ส่งสถานะปุ่มหยุดมาทุกแพ็กเก็ต
                set_stopped(bool(d["s"]), "สถานะจาก Node A")
            elif nodes["A"].rebooted:                     # firmware เก่า: Node A รีบูต = ปุ่มหยุดถูกล้าง
                set_stopped(False, "Node A รีบูต")
            nodes["A"].rebooted = False
        log_row("packets", [round(time.time(), 3), n, d["seq"], d.get("a", 0), d.get("b", 0), d.get("p", 0), d.get("rtt", 0), d.get("try", 0), int(n in sim)],
                ["t", "node", "seq", "a", "b", "present", "espnow_rtt_ms", "retries", "simulated"])
        if (n == "A" and config.BINS_ON_NODE_A) or (n == "B" and n not in sim):
            pair = (d.get("b", 0), d.get("c", 0)) if n == "A" else (d["a"], d["b"])
            for k, cm in zip(("semi", "ripe"), pair):
                bins[k] = level(cm)
                if bins[k] >= config.BIN_ALERT_PCT and not bin_alerted[k]:
                    discord(f"🧺 ถัง{LABELS[k]}เต็ม {bins[k]:.0f}% ให้เปลี่ยนถัง")
                    bin_alerted[k] = True
                elif bins[k] < 70:
                    bin_alerted[k] = False
        if n != "A":
            return
        g = d["a"]
        if g > config.MIN_GRAMS:                      # KY-032 bypass: ตัดเกรดด้วยน้ำหนักอย่างเดียว
            if t_detect is None:
                t_detect = time.time()
            weights.append(g)
            if not graded and not stopped and len(weights) == stable_n and max(weights) - min(weights) < 5:
                grade(g)
        elif g < config.MIN_GRAMS:                    # รีเซ็ตด้วยน้ำหนักอย่างเดียว (KY-032 bypass)
            graded, t_detect = False, None                # ธง SG90 360 ไม่ต้องกลับจุดพัก (ส่ง rest 170 = ส่ายซ้ำ)
            weights.clear()

    def summary():
        now = time.time()
        pm = sorted(net.pub_ms)
        s = [f"uptime {(now - T0) / 3600:.2f} h"]
        for n, x in nodes.items():
            s.append(f"node {n}{' (sim)' if n in sim else ''}: got {x.got} lost {x.lost} dup {x.dup} PDR {x.pdr():.2%}")
        if pm:
            s.append(f"MQTT publish->PUBACK ms: mean {sum(pm) / len(pm):.0f} min {pm[0]:.0f} max {pm[-1]:.0f}")
        s.append("counts " + json.dumps(counts))
        open("logs/summary.txt", "w").write("\n".join(s) + "\n")

    print("gateway running ... (Ctrl+C เพื่อหยุด)")
    try:
        while True:
            try:
                d = inbox.get(timeout=0.1)
            except queue.Empty:
                d = {}
            if d:
                if "n" in d:
                    on_node(d)
                elif d.get("evt") in ("stop", "resume"):
                    set_stopped(d["evt"] == "stop", "event")
                elif d.get("evt") == "timeout":
                    print("Node A timeout: servo parked (M7)")
            now = time.time()
            if now - t_hb > 2:
                send("H")
                t_hb = now
            if sim and now - t_sim > 2:                     # node จำลอง (ไม่ใช่ของจริง)
                for n in sim:
                    sim_seq[n] += 1
                    if random.random() > 0.02:
                        on_node({"n": n, "seq": sim_seq[n], "a": round(random.uniform(8, 20), 1), "b": round(random.uniform(8, 20), 1), "p": 1})
                t_sim = now
            if now - t_pub > 1:
                data = {"stopped": int(stopped), "uptime_h": round((now - T0) / 3600, 2),
                        "grade": last["grade"], "conf": last["conf"], "method": last["method"]}
                for n, x in nodes.items():
                    online = int(now - x.last_rx < 10)
                    data[f"node_{n.lower()}_online"] = online
                    data[f"pdr_{n.lower()}"] = round(x.pdr() * 100, 2)
                    if not online and x.got and not x.alerted and n not in sim:
                        discord(f"🔌 Node {n} เงียบเกิน 10 วินาที")
                        x.alerted = True
                a = nodes["A"].d
                try:
                    data["light_clear"] = st.tcs.read()[3]      # แสงในกล่องจาก TCS34725 (แทน BH1750)
                except Exception:
                    pass
                data.update(weight_a=a.get("a", 0), present_a=a.get("p", 0), rtt_a=a.get("rtt", 0),
                            bin_semi=bins["semi"], bin_ripe=bins["ripe"])
                net.publish(data, keep=(int(now) % 10 == 0))   # ตอนเน็ตหลุดเก็บสถานะทุก 10 s
                t_pub = now
            if now - t_sum > 60:
                summary()
                t_sum = now
    except KeyboardInterrupt:
        send(f"S {config.ANGLE['rest']}")
        summary()
        print("หยุดแล้ว ดูตัวเลขที่ logs/summary.txt")


if __name__ == "__main__":
    main()
