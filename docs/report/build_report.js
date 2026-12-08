// สร้างรายงาน: node build_report.js  ->  report_3colors.docx
// ข้อความใน [[...]] = ช่องที่ต้องเติม (ไฮไลต์เหลือง), **...** = ตัวหนา
// ตัวเลขผลวัดแก้ที่ M (ด้านล่าง) แล้วรันใหม่
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun,
  HeadingLevel, AlignmentType, WidthType, ShadingType, BorderStyle, LevelFormat,
  PageBreak, Footer, PageNumber, TableOfContents,
} = require("docx");

const FONT = "Leelawadee UI";
const W = 9026; // A4 - ขอบ 1 นิ้ว (DXA)

// ---------------- ตัวเลขผลวัด (เติมจาก logs ของ Pi) ----------------
const M = {
  uptime: "[[uptime h]]",
  pdrA: "[[PDR A %]]", gotA: "[[got]]", lostA: "[[lost]]", dupA: "[[dup]]",
  pdrB: "[[PDR B %]]", gotB: "[[got]]", lostB: "[[lost]]", dupB: "[[dup]]",
  rtt: ["[[mean]]", "[[min]]", "[[max]]", "[[n]]"],
  decide: ["[[mean]]", "[[min]]", "[[max]]", "[[n]]"],
  netpie: ["[[mean]]", "[[min]]", "[[max]]", "[[n]]"],
  acc: "[[accuracy %]]", rows: "[[n ภาพ]]", mangoes: "[[n ลูก]]",
  weight: ["[[mean error g]]", "[[max error g]]", "[[n]]"],
};

// ---------------- helpers ----------------
function runs(text, base = {}) {
  const out = [];
  const re = /(\[\[.*?\]\]|\*\*.*?\*\*|`.*?`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
    const t = m[0];
    if (t.startsWith("[[")) out.push(new TextRun({ text: t.slice(2, -2), font: FONT, highlight: "yellow", ...base }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), font: "Consolas", ...base, size: (base.size || 21) - 2 }));
    else out.push(new TextRun({ text: t.slice(2, -2), font: FONT, bold: true, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t, o.run), spacing: { after: 100, line: 276 }, alignment: o.align, ...o.p });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const B = (t, lvl = 0) => new Paragraph({ numbering: { reference: "bul", level: lvl }, children: runs(t), spacing: { after: 40, line: 264 } });
const N = (t) => new Paragraph({ numbering: { reference: "num", level: 0 }, children: runs(t), spacing: { after: 40, line: 264 } });
const CAP = (t) => new Paragraph({ children: runs(t, { italics: true, size: 18 }), alignment: AlignmentType.CENTER, spacing: { before: 60, after: 160 } });
const CODE = (t) => new Paragraph({
  children: [new TextRun({ text: t, font: "Consolas", size: 17 })],
  shading: { type: ShadingType.CLEAR, fill: "F2F2F2", color: "auto" }, spacing: { after: 120 },
});

const border = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(widths, rows, { header = true, size = 18 } = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: widths,
    rows: rows.map((r, i) => new TableRow({
      tableHeader: header && i === 0,
      children: r.map((c, j) => new TableCell({
        width: { size: widths[j], type: WidthType.DXA },
        borders,
        margins: { top: 50, bottom: 50, left: 90, right: 90 },
        shading: header && i === 0 ? { type: ShadingType.CLEAR, fill: "DCE6F2", color: "auto" } : undefined,
        children: String(c).split("\n").map((line) => new Paragraph({
          children: runs(line, { size, bold: header && i === 0 ? true : undefined }),
          spacing: { after: 0, line: 252 },
        })),
      })),
    })),
  });
}
const gap = () => new Paragraph({ children: [], spacing: { after: 80 } });

// ---------------- เนื้อหา ----------------
const img = fs.readFileSync(path.join(__dirname, "..", "architecture.png"));

const cover = [
  new Paragraph({ children: [], spacing: { before: 2200 } }),
  P("**Fruit Ripeness Grader**", { align: AlignmentType.CENTER, run: { size: 48 } }),
  P("เครื่องคัดเกรดความสุกมะม่วงด้วยกล้อง เซนเซอร์สี และ AI", { align: AlignmentType.CENTER, run: { size: 30 } }),
  new Paragraph({ children: [], spacing: { after: 400 } }),
  P("รายงานโครงงาน Final Project 2026: Smart Devices", { align: AlignmentType.CENTER, run: { size: 24 } }),
  P("รายวิชา Embedded System (CEDT)", { align: AlignmentType.CENTER, run: { size: 24 } }),
  P("คณะวิศวกรรมศาสตร์ จุฬาลงกรณ์มหาวิทยาลัย", { align: AlignmentType.CENTER, run: { size: 24 } }),
  new Paragraph({ children: [], spacing: { after: 400 } }),
  P("**ทีม 3colors**", { align: AlignmentType.CENTER, run: { size: 26 } }),
  P("[[ชื่อ-นามสกุล สมาชิก 1]]  [[รหัสนิสิต]]", { align: AlignmentType.CENTER }),
  P("[[ชื่อ-นามสกุล สมาชิก 2]]  [[รหัสนิสิต]]", { align: AlignmentType.CENTER }),
  P("[[ชื่อ-นามสกุล สมาชิก 3]]  [[รหัสนิสิต]]", { align: AlignmentType.CENTER }),
  P("[[ชื่อ-นามสกุล สมาชิก 4 (ถ้ามี)]]  [[รหัสนิสิต]]", { align: AlignmentType.CENTER }),
  new Paragraph({ children: [], spacing: { after: 400 } }),
  P("Git repository: https://github.com/UpDowLR/3color_embed", { align: AlignmentType.CENTER }),
  P("8 ธันวาคม 2569", { align: AlignmentType.CENTER }),
  new Paragraph({ children: [new PageBreak()] }),
  P("**สารบัญ**", { run: { size: 28 } }),
  new TableOfContents("สารบัญ", { hyperlink: true, headingStyleRange: "1-2" }),
  P("(ใน Word: คลิกขวาที่สารบัญ → Update Field เพื่อให้เลขหน้าขึ้น)", { run: { size: 16, italics: true, color: "808080" } }),
  new Paragraph({ children: [new PageBreak()] }),
];

const s1 = [
  H1("1. บทนำและปัญหา"),
  H2("1.1 ปัญหาและผู้ใช้"),
  P("ร้านผลไม้ แผงในตลาด และสวนขนาดเล็กคัดเกรดความสุกของมะม่วงด้วยตาและมือ ผลการคัดจึงขึ้นกับประสบการณ์และสภาพแสงของแต่ละคน ใช้เวลานานเมื่อของเข้ามามาก และลูกที่สุกเกินมักถูกปนอยู่กับลูกอื่นจนขายไม่ทัน ทำให้สูญเสียทั้งสินค้าและเวลา เครื่องคัดเกรดเชิงพาณิชย์ที่มีอยู่ออกแบบมาสำหรับโรงคัดบรรจุขนาดใหญ่และราคาสูงเกินกว่าผู้ขายรายย่อยจะลงทุนได้"),
  P("ผู้ใช้เป้าหมาย: [[ระบุผู้ใช้จริง / ร้าน / สถานที่ เช่น แผงผลไม้ที่ ... หรือคนในครอบครัวที่ขายมะม่วง]]"),
  P("หลักฐานประกอบ: [[ข้อมูลจากการสัมภาษณ์/สังเกต เช่น จำนวนลูกที่คัดต่อวัน เวลาที่ใช้ อัตราลูกเสีย ภาพหน้างาน]]"),
  H2("1.2 วัตถุประสงค์"),
  N("คัดมะม่วงทีละลูกเป็น 3 เกรด (ดิบ / กึ่งสุก / สุก) ด้วย AI จากภาพและเซนเซอร์สี และชี้ถังที่ต้องใส่ด้วยเข็มบนหน้าปัด โดยมีเป้าความแม่นยำ ≥ [[เป้า % จาก proposal]]"),
  N("ตัดสินและสั่งเข็มภายใน [[เป้า วินาที]] หลังวางผลไม้นิ่ง"),
  N("ส่งข้อมูลจาก sensor node ถึง gateway อย่างเชื่อถือได้ (PDR ≥ [[เป้า %]]) และไม่เสียข้อมูลเมื่อ WiFi หรืออินเทอร์เน็ตหลุดชั่วคราว"),
  N("แสดงผลบน dashboard บน cloud และแจ้งเตือนผู้ใช้เมื่อเจอลูกสุก ถังเต็ม AI ไม่แน่ใจ หรือระบบขัดข้อง"),
  H2("1.3 ขอบเขต"),
  P("ระบบคัดทีละลูกบนแท่นชั่งในกล่องที่ควบคุมแสง ใช้กับมะม่วงพันธุ์ [[ระบุพันธุ์]] เท่านั้น ไม่ได้ตรวจรสชาติหรือความหวานภายใน และไม่มีสายพานลำเลียงอัตโนมัติ (ผู้ใช้วางและย้ายผลไม้ลงถังเองตามที่เข็มชี้)"),
];

const s2 = [
  H1("2. งานที่เกี่ยวข้องและระบบที่คล้ายกัน"),
  table([2000, 3400, 3626], [
    ["ระบบ", "วิธีทำงาน", "ข้อเด่น / ข้อจำกัดเมื่อเทียบกับงานนี้"],
    ["คัดด้วยตาคน (วิธีปัจจุบัน)", "ดูสีผิว กดดูความนิ่ม", "ไม่มีต้นทุนอุปกรณ์ แต่ผลไม่สม่ำเสมอ ช้า และไม่มีข้อมูลย้อนหลัง"],
    ["เครื่องวัด NIR แบบมือถือ เช่น Felix F-750 [1]", "สเปกตรัมใกล้อินฟราเรดประเมิน dry matter / Brix แบบไม่ทำลาย", "แม่นยำเรื่องคุณภาพภายใน แต่ราคาสูง วัดทีละจุด ไม่บอกถังปลายทาง ไม่มีระบบแจ้งเตือน"],
    ["เครื่องคัดเชิงแสงในโรงคัดบรรจุ เช่น TOMRA [2]", "กล้องหลายตัวบนสายพาน + ซอฟต์แวร์จำแนก", "ปริมาณงานสูงมาก แต่ใหญ่และแพงเกินผู้ขายรายย่อย"],
    ["งานวิจัยจำแนกความสุกจากภาพ [[อ้างอิง paper 1–2 ฉบับ]]", "CNN / สีใน HSV จากภาพถ่าย", "ส่วนใหญ่เป็นซอฟต์แวร์บนคอมพิวเตอร์ ไม่ได้ต่อกับ actuator และ cloud"],
    ["**งานนี้**", "กล้อง + TCS34725 + Random Forest บน Pi 5, ESP32 สองตัว, NETPIE, Discord", "ราคาต่ำ ชี้ถังอัตโนมัติ วัดระดับถัง มี failsafe ส่งให้คนตรวจเมื่อไม่แน่ใจ แต่ประเมินได้เฉพาะสีผิว"],
  ]),
  gap(),
];

const s3 = [
  H1("3. การออกแบบระบบ"),
  H2("3.1 ภาพรวม"),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new ImageRun({ type: "png", data: img, transformation: { width: 600, height: 202 } })] }),
  CAP("รูปที่ 1 ภาพรวมระบบ: Node A, Node B → Pi 5 gateway → NETPIE / Discord"),
  P("ผู้ใช้วางมะม่วงบนแท่นของ Node A เมื่อ KY-032 เห็นผลไม้และน้ำหนักจาก load cell นิ่ง 3 ค่าติดกัน (ต่างกันไม่เกิน 5 g) gateway บน Pi 5 จะถ่ายภาพและอ่าน TCS34725 แล้วให้ Random Forest ตัดสินเกรด จากนั้นส่งคำสั่ง `S <มุม>` ให้ Node A หมุนเข็มชี้ถัง Node B วัดระดับถังกึ่งสุกและถังสุกด้วย HC-SR04 ทุกเครื่องเชื่อมต่อ hotspot เดียวกัน คุยกันผ่าน mosquitto บน Pi และ gateway ส่งข้อมูลขึ้น NETPIE ผ่าน MQTT over TLS"),
  H2("3.2 รายการอุปกรณ์ (BOM)"),
  table([1700, 3700, 3626], [
    ["บอร์ด", "อุปกรณ์", "หน้าที่"],
    ["Node A (ESP32)", "HX711 + load cell 1 kg", "ชั่งน้ำหนัก (sensor ชนิดที่ 1)"],
    ["", "KY-032 IR obstacle", "ตรวจว่ามีผลไม้บนแท่น ผ่าน interrupt (ชนิดที่ 2)"],
    ["", "Servo SG90 360° (continuous)", "หมุนเข็มชี้ถังบนหน้าปัด (actuator)"],
    ["", "ปุ่ม KY-004", "หยุดฉุกเฉิน"],
    ["Node B (ESP32)", "HC-SR04 x2 (+ วงจรแบ่งแรงดัน 1k/2k ที่ ECHO)", "วัดระดับถังกึ่งสุก / สุก (ชนิดที่ 3)"],
    ["Gateway (Pi 5)", "USB webcam", "ภาพผิวมะม่วง (ชนิดที่ 4)"],
    ["", "TCS34725 (I2C)", "สี RGB + ความสว่างในกล่อง (ชนิดที่ 5)"],
  ]),
  P("การเปลี่ยนจาก proposal: [[เช่น เปลี่ยน servo MG996R เป็น SG90 360° เพราะ ...; ตัด BH1750 แล้วใช้ช่อง Clear ของ TCS34725 วัดแสงแทน เพราะ ...; เปลี่ยนลิงก์ node–gateway จาก ESP-NOW เป็น WiFi/MQTT เพราะ ...]]"),
  H2("3.3 Sensor node A (แท่นชั่ง + เข็มชี้)"),
  P("เฟิร์มแวร์ใช้ FreeRTOS แบ่งงาน 3 task สื่อสารผ่าน queue 2 ตัวและ task notification:"),
  table([1500, 1300, 6226], [
    ["Task", "Priority / core", "หน้าที่และเหตุผล"],
    ["net", "3 / core 0", "ดูแล WiFi + MQTT ส่งข้อมูลทีละชุดแล้วรอ ACK รับคำสั่ง servo ตรวจปุ่มหยุดและ timeout ได้ priority สูงสุดเพราะต้องตอบ ACK/คำสั่งให้ทันและอยู่ core เดียวกับ WiFi stack"],
    ["sense", "2 / core 1", "อ่าน HX711 + KY-032 ทุก 1 s หรือทันทีที่ ISR ปลุก แล้วใส่ qOut (64 ช่อง เต็มแล้วทิ้งอันเก่าสุด)"],
    ["servo", "2 / core 1", "รับมุมจาก qServo (4 ช่อง) แล้วหมุนแบบจับเวลา หยุดทันทีถ้ากดปุ่มหยุด แยก task เพื่อไม่ให้การหมุน (~0.5–1 s) บล็อกการส่งข้อมูล"],
  ]),
  gap(),
  B("**Interrupt (E2):** KY-032 ต่อแบบ CHANGE ไปที่ `onIR()` ซึ่งอยู่ใน IRAM และทำแค่ `vTaskNotifyGiveFromISR` ให้ sense task ตื่นไปอ่านค่า (deferred processing) จึงไม่ต้อง poll ขาสัญญาณ"),
  B("**Driver HX711 เขียนเอง (E8):** bit-bang 24 clock อ่านค่า 24 บิตแบบ two's complement และ clock ที่ 25 เลือก gain 128 ช่วง clock อยู่ใน critical section เพราะถ้า SCK ค้าง HIGH เกิน 60 µs HX711 จะเข้าโหมด power-down ค่า calibrate เก็บใน NVS (Preferences)"),
  B("**Servo 360° แบบไม่มี feedback:** ก่อนชี้ทุกครั้งจะหมุนกลับไปชนจุดพัก (170°) ก่อน แล้วหมุนออกตามเวลา = (170 − มุม) × ms ต่อองศา ความคลาดเคลื่อนจึงไม่สะสม และ detach สัญญาณเมื่อหยุดเพื่อไม่ให้เข็มไหล"),
  B("**Safety (M7):** ปุ่มหยุด (debounce 300 ms) หยุดเข็มกลางทางและพาเข็มกลับที่พัก ถ้า Pi เงียบเกิน 15 s (heartbeat `H` ทุก 2 s หาย) เข็มกลับที่พักเอง"),
  H2("3.4 Sensor node B (ถังรับ)"),
  P("อ่าน HC-SR04 สองตัวทุก 2 s (เฉลี่ย 3 ครั้ง, timeout 30 ms) ขา ECHO 5 V ผ่านวงจรแบ่งแรงดันลงเหลือ ~3.3 V ข้อมูลเก็บใน ring buffer 32 ชุดก่อนส่ง ถ้าไม่ได้ ACK หรือ WiFi หลุดข้อมูลจะค้างใน buffer และถูกส่งตามเมื่อกลับมา (store-and-forward) gateway แปลงระยะเป็นเปอร์เซ็นต์ความเต็มจากระยะถังว่าง 20 cm และถังเต็ม 6 cm"),
  H2("3.5 Gateway และ AI (Raspberry Pi 5)"),
  B("รับข้อความจาก `fg/node/+` ตอบ ACK ทันทีแม้เป็นแพ็กเก็ตซ้ำ ใช้ `seq` ตัดซ้ำและนับแพ็กเก็ตที่หาย (PDR) แยกตาม node ID จึงเพิ่ม node ได้โดยไม่ต้องแก้โครงสร้าง"),
  B("**Feature 7 ตัว:** ค่าเฉลี่ย H, S, V ของผิวและสัดส่วนพิกเซลมืด (จุดช้ำ) จากภาพที่ตัดพื้นหลังด้วย mask บน S/V + contour ที่ใหญ่ที่สุด และ R/G, B/G, Clear จาก TCS34725 (driver ระดับ register เขียนเองผ่าน smbus2) ไม่ใช้น้ำหนักเป็น feature"),
  B("**โมเดล:** Random Forest 200 ต้น `class_weight=balanced` เก็บข้อมูลด้วย `collect.py` (หลายมุมต่อลูก) และวัดผลแบบ leave-one-mango-out เพื่อไม่ให้ภาพของลูกเดียวกันอยู่ทั้งชุด train และ test"),
  B("**Failsafe:** ถ้าความมั่นใจของ RF < 0.60 ใช้ R/G, B/G เทียบค่าเฉลี่ยของแต่ละเกรด ถ้าระยะใกล้สุดยังไม่ชัด (ไม่น้อยกว่า 0.8 เท่าของอันดับสอง) เข็มชี้ \"รอคนตรวจ\" และแจ้ง Discord"),
  H2("3.6 รูปแบบข้อความ"),
  table([2000, 1600, 5426], [
    ["Topic", "ทิศทาง", "เนื้อหา"],
    ["fg/node/A, fg/node/B", "node → Pi", "JSON: n (node ID), seq, a, b, c, p (มีผลไม้), cal, rtt (ms), try"],
    ["fg/ack/A, fg/ack/B", "Pi → node", "เลข seq ที่ได้รับ"],
    ["fg/cmd/A", "Pi → Node A", "`S <องศา>` หมุนเข็ม, `H` heartbeat ทุก 2 s"],
    ["fg/evt/A", "Node A → Pi", "{\"evt\": \"stop\" | \"resume\" | \"timeout\"}"],
    ["@shadow/data/update", "Pi → NETPIE", "{\"data\": {grade, conf, method, weight_a, bin_semi, bin_ripe, node_a_online, pdr_a, ...}}"],
  ]),
  gap(),
  CODE('{"n":"A","seq":1532,"a":312.4,"b":0,"c":0,"p":1,"cal":1,"rtt":38,"try":0}'),
  P("ฟิลด์ a/b มีความหมายตาม node (Node A: a = กรัม, Node B: a/b = ระยะถัง 1/2 เป็น cm) เพื่อให้ทุก node ใช้ parser เดียวกัน"),
  H2("3.7 Cloud, dashboard และการแจ้งเตือน"),
  P("gateway ส่งสถานะทุก 1 s และผลคัดทุกลูกไปที่ NETPIE shadow ผ่าน MQTT over TLS พอร์ต 8883 (ตรวจ certificate ด้วย CA ของระบบ, ยืนยันตัวตนด้วย Client ID / Token / Secret ที่อยู่ใน config.py ซึ่งไม่ถูก commit) ถ้าเชื่อมต่อไม่ได้ ข้อความถูกเขียนลง queue.jsonl และส่งตามเมื่อต่อได้ dashboard บน NETPIE แสดง [[เกรดล่าสุด ความมั่นใจ จำนวนแต่ละเกรด ระดับถัง สถานะ node และ PDR — ใส่ภาพ dashboard]]"),
  table([4000, 5026], [
    ["เหตุการณ์ที่แจ้ง Discord", "เงื่อนไข"],
    ["มะม่วงสุกพร้อมขาย / AI ไม่แน่ใจ", "ทุกครั้งที่ตัดสินได้เกรดสุก หรือได้ \"รอคนตรวจ\""],
    ["ถังเต็ม", "ระดับ ≥ 90% (แจ้งซ้ำได้หลังลดต่ำกว่า 70%)"],
    ["Node เงียบ", "ไม่ได้รับข้อมูลเกิน 10 s"],
    ["ปุ่มหยุด / ปลดปุ่มหยุด", "Node A ส่ง fg/evt/A"],
    ["อินเทอร์เน็ตกลับมา", "บอกระยะเวลาที่หลุดและส่งข้อมูลค้าง"],
  ]),
  gap(),
  H2("3.8 Embedded Engineering Depth"),
  table([2200, 6826], [
    ["รายการ", "สิ่งที่ทำ"],
    ["E1 RTOS", "3 task priority ตามความเร่งด่วน + qOut, qServo + task notify (หัวข้อ 3.3)"],
    ["E2 Interrupt", "KY-032 → ISR → task notify"],
    ["E4 Reliable comm.", "ACK/retry 3 ครั้ง × 300 ms, queue ไม่ลบจนได้ ACK, ตัดซ้ำด้วย seq, NETPIE store-and-forward"],
    ["E5 Security", "MQTT over TLS + credential ไปยัง NETPIE, ไม่มี secret ใน repo (secrets.h, config.py อยู่ใน .gitignore)"],
    ["E8 Driver", "HX711 bit-bang ระดับบิต และ TCS34725 ระดับ register"],
  ]),
  gap(),
];

const s4 = [
  H1("4. การทดสอบและผลวัด"),
  H2("4.1 แผนการทดสอบ"),
  table([700, 2500, 3326, 2500], [
    ["ID", "กรณี", "ขั้นตอน", "ผล"],
    ["T1", "ปกติ: คัด 3 เกรด", "วางลูกดิบ / กึ่งสุก / สุก อย่างละ [[n]] ครั้ง", "[[เข็มชี้ถูก x/n]]"],
    ["T2", "ขอบ: แท่นว่าง / ของเบา < 50 g", "วางของเบาหรือไม่วาง", "[[ไม่ตัดสิน ✓/✗]]"],
    ["T3", "ขอบ: น้ำหนักไม่นิ่ง", "ยังจับลูกไว้ขณะวาง", "[[รอจนนิ่ง 3 ค่า]]"],
    ["T4", "ขอบ: AI ไม่แน่ใจ", "วางลูกสีก้ำกึ่ง / ของที่ไม่ใช่มะม่วง", "[[เข็มชี้รอตรวจ + Discord]]"],
    ["T5", "ขอบ: ถังเต็ม", "เติมของในถังจนระดับ ≥ 90%", "[[Discord ภายใน ... s]]"],
    ["T6", "ล้มเหลว: กดปุ่มหยุดขณะเข็มหมุน", "กดปุ่มระหว่างหมุน", "[[หยุดทันที + กลับที่พัก]]"],
    ["T7", "ล้มเหลว: Pi หยุดทำงาน", "หยุด gateway.py ขณะเข็มชี้อยู่", "[[เข็มกลับที่พักใน 15 s]]"],
    ["T8", "ล้มเหลว: WiFi หลุด", "ปิด hotspot [[30]] s แล้วเปิด", "[[node ต่อใหม่เอง, ข้อมูลใน buffer ส่งครบ, lost = ...]]"],
    ["T9", "ล้มเหลว: อินเทอร์เน็ตหลุด", "ตัดเน็ตของ hotspot [[60]] s", "[[queue.jsonl ส่งตามครบ + Discord]]"],
    ["T10", "ล้มเหลว: ไฟดับ node", "ถอดไฟ Node A / B แล้วเสียบใหม่", "[[กลับมาทำงานเอง, gateway รีเซ็ต seq]]"],
    ["T11", "ล้มเหลว: ถอดเซนเซอร์", "ถอด HX711 / HC-SR04", "[[อ่านได้ 0, ระบบไม่ค้าง]]"],
  ], { size: 17 }),
  gap(),
  H2("4.2 ตัวชี้วัดเชิงปริมาณ"),
  table([2400, 3826, 700, 700, 700, 700], [
    ["ตัวชี้วัด", "วิธีวัด", "n", "mean", "min", "max"],
    ["Latency node → ACK (ms)", "ฟิลด์ rtt: เวลาตั้งแต่ publish จนได้ ACK บน ESP32 (logs/packets.csv)", M.rtt[3], M.rtt[0], M.rtt[1], M.rtt[2]],
    ["Latency ตรวจเจอ → สั่ง servo (ms)", "detect_to_servo_ms ใน logs/grades.csv (นับจาก KY-032 เห็นผลไม้)", M.decide[3], M.decide[0], M.decide[1], M.decide[2]],
    ["Gateway → NETPIE (ms)", "publish → PUBACK QoS 1 (logs/summary.txt)", M.netpie[3], M.netpie[0], M.netpie[1], M.netpie[2]],
    ["ความคลาดเคลื่อนน้ำหนัก (g)", "เทียบตาชั่งดิจิทัล [[รุ่น]]", M.weight[2], M.weight[0], "–", M.weight[1]],
  ], { size: 17 }),
  gap(),
  table([2400, 6626], [
    ["ตัวชี้วัด", "ผล (logs/summary.txt, ช่วงทดสอบ [[วันที่-เวลา]])"],
    ["Packet delivery rate Node A", `${M.pdrA} (got ${M.gotA}, lost ${M.lostA}, dup ${M.dupA})`],
    ["Packet delivery rate Node B", `${M.pdrB} (got ${M.gotB}, lost ${M.lostB}, dup ${M.dupB})`],
    ["Uptime ต่อเนื่อง", `${M.uptime} ชั่วโมง`],
    ["AI accuracy (leave-one-mango-out)", `${M.acc} จาก ${M.rows} ภาพ ${M.mangoes} ลูก (gateway/train_report.txt)`],
  ], { size: 17 }),
  gap(),
  P("Confusion matrix และ precision/recall ต่อเกรด: [[วางจาก train_report.txt]]"),
];

const s5 = [
  H1("5. อภิปรายและสรุป"),
  H2("5.1 เทียบกับวัตถุประสงค์"),
  table([3000, 2000, 2000, 2026], [
    ["วัตถุประสงค์", "เป้า", "วัดได้", "ผ่าน?"],
    ["ความแม่นยำการคัด", "[[เป้า]]", M.acc, "[[ ]]"],
    ["เวลาตัดสิน", "[[เป้า]]", `${M.decide[0]} ms`, "[[ ]]"],
    ["PDR node → gateway", "[[เป้า]]", `${M.pdrA} / ${M.pdrB}`, "[[ ]]"],
    ["ไม่เสียข้อมูลเมื่อเน็ตหลุด", "ส่งตามครบ", "[[ผล T8, T9]]", "[[ ]]"],
  ]),
  gap(),
  H2("5.2 เทียบกับระบบที่มีอยู่"),
  P("เทียบกับการคัดด้วยตา ระบบให้ผลสม่ำเสมอและเก็บข้อมูลย้อนหลังได้ โดยใช้เวลาตัดสิน [[mean]] ms ต่อลูก เทียบกับเครื่อง NIR แบบมือถือ [1] ระบบนี้ราคาต่ำกว่ามากและชี้ถังปลายทางได้ แต่ประเมินได้จากสีผิวเท่านั้น จึงไม่แม่นเท่าเมื่อสีผิวไม่สัมพันธ์กับความสุกภายใน เทียบกับเครื่องคัดในโรงคัดบรรจุ [2] ปริมาณงานต่ำกว่ามาก (ทีละลูก) แต่เหมาะกับขนาดของผู้ขายรายย่อย [[เติมราคาอุปกรณ์รวมของระบบนี้ ≈ ... บาท]]"),
  H2("5.3 ข้อจำกัดและงานต่อไป"),
  B("ข้อมูลฝึกมีจำนวนน้อย ([[n]] ลูก) และเก็บในแสงของกล่องเดียว ควรเก็บเพิ่มหลายพันธุ์และหลายสภาพแสง"),
  B("servo 360° เป็นแบบ open-loop อาศัยการชนจุดพัก ถ้าเปลี่ยนเป็น servo มาตรฐานหรือใส่ encoder จะชี้ได้แม่นยำกว่า"),
  B("ลิงก์ node–gateway บน LAN ยังไม่เข้ารหัส และ node ใช้ไฟต่อเนื่อง (ยังไม่ได้ทำ low power)"),
  B("ถ้าถอด TCS34725 ขณะ gateway ทำงาน การอ่านจะ error และโปรแกรมหยุด ควรครอบด้วย try/except และให้รันเป็น systemd service เพื่อกลับมาเองหลังไฟดับ"),
  H2("5.4 สรุป"),
  P("ทีมสร้างเครื่องคัดเกรดความสุกมะม่วงที่ทำงานครบวงจรตั้งแต่ sensor node ถึง cloud: ESP32 สองตัวส่งข้อมูลผ่าน MQTT พร้อม ACK และ store-and-forward, Pi 5 ใช้ Random Forest จากภาพและเซนเซอร์สีตัดสินเกรดแล้วสั่ง servo ชี้ถังแบบ closed loop, ข้อมูลขึ้น NETPIE ผ่าน TLS และแจ้งเตือนทาง Discord [[สรุปผลวัดหลัก 1–2 ประโยค]]"),
];

const s6 = [
  H1("6. บทบาทสมาชิก, Git และการใช้เครื่องมือ AI"),
  table([2300, 2200, 3326, 1200], [
    ["สมาชิก", "บทบาท", "งานที่ทำ", "Git"],
    ["[[ชื่อ]]", "[[System Architect & Integration]]", "[[ออกแบบ message format, gateway.py, รวมระบบ]]", "Zouya"],
    ["[[ชื่อ]]", "[[Embedded Dev (Sensor Node)]]", "[[เฟิร์มแวร์ Node A: FreeRTOS, HX711, servo]]", "anupatcu111"],
    ["[[ชื่อ]]", "[[Embedded Dev (Sensor Node)]]", "[[เฟิร์มแวร์ Node B]]", "Tonkaw"],
    ["[[ชื่อ]]", "[[UI/UX & Dashboard / PM & Test]]", "[[NETPIE dashboard, Discord, แผนทดสอบ]]", "[[ ]]"],
  ]),
  gap(),
  P("Git repository: https://github.com/UpDowLR/3color_embed"),
  P("**การใช้เครื่องมือ AI:** ทีมใช้ Claude (Anthropic) ช่วยร่างรายงานฉบับนี้ README ตาราง evidence และ script วิดีโอ [[ระบุเพิ่ม: เครื่องมือ AI ที่ใช้ตอนเขียนโค้ด ส่วนไหน (เช่น gateway.py, driver HX711) และสมาชิกตรวจ/แก้อะไรเอง]] สมาชิกทุกคนตรวจและอธิบายโค้ดในส่วนของตนเองได้"),
  P("**Library ที่ใช้:** PubSubClient, ESP32Servo, paho-mqtt, OpenCV, scikit-learn, NumPy, smbus2, requests"),
];

const refs = [
  new Paragraph({ children: [new PageBreak()] }),
  H1("อ้างอิง"),
  P("[1] Felix Instruments, \"F-750 Produce Quality Meter.\" https://felixinstruments.com"),
  P("[2] TOMRA Food, \"Sorting solutions for fresh produce.\" https://www.tomra.com/food"),
  P("[3] NECTEC, \"NETPIE IoT platform.\" https://netpie.io"),
  P("[4] Avia Semiconductor, \"HX711 24-bit ADC for weigh scales,\" datasheet."),
  P("[5] ams AG, \"TCS3472 color light-to-digital converter with IR filter,\" datasheet."),
  P("[6] F. Pedregosa et al., \"Scikit-learn: Machine Learning in Python,\" JMLR 12, pp. 2825–2830, 2011."),
  P("[7] FreeRTOS, \"FreeRTOS Reference Manual.\" https://www.freertos.org"),
  P("[[เพิ่ม paper งานวิจัยจำแนกความสุกมะม่วงจากภาพที่อ้างในบทที่ 2]]"),
];

const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: 21, language: { value: "th-TH", bidirectional: "th-TH" } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 30, bold: true, color: "1F3864" },
        paragraph: { spacing: { before: 280, after: 120 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "2E5597" },
        paragraph: { spacing: { before: 200, after: 80 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 260 } } } }] },
      { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 300 } } } }] },
    ],
  },
  features: { updateFields: true },
  sections: [
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
      children: cover },
    { properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 }, pageNumbers: { start: 1 } } },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })] })] }) },
      children: [...s1, ...s2, ...s3, ...s4, ...s5, ...s6, ...refs] },
  ],
});

Packer.toBuffer(doc).then((buf) => {
  const out = path.join(__dirname, "report_3colors.docx");
  fs.writeFileSync(out, buf);
  console.log("wrote", out);
});
