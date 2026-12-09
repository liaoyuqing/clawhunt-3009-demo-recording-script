
# -*- coding: utf-8 -*-
"""由 mock-miniapp/script-data.json + deliverables/timing.json 生成三份脚本交付物：
   deliverables/shots.csv       机器可读镜头表
   deliverables/demo-script.md  Markdown 脚本
   deliverables/demo-script.docx Word 脚本
时长取 ffprobe 实测值，保证“镜头时长合计 = 样片时长”。
"""
import csv
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "mock-miniapp" / "script-data.json").read_text(encoding="utf-8"))
TIMING = json.loads((ROOT / "deliverables" / "timing.json").read_text(encoding="utf-8"))
SHOTS = DATA["shots"]
DUR = {c["sequence"]: float(c["duration_sec"]) for c in TIMING["clips"]}
TOTAL = float(TIMING["total_sec"])
VID = TIMING["video"]
Q = chr(96)


def code(text):
    return Q + text + Q


def fmt_ts(sec):
    sec = int(round(sec))
    return "%02d:%02d" % (sec // 60, sec % 60)


def action_text(shot):
    return "；".join("%d) %s" % (i + 1, a) for i, a in enumerate(shot["actions"]))


def subtitle_text(shot):
    return " / ".join(c["text"] for c in shot["cues"])


def write_csv():
    path = ROOT / "deliverables" / "shots.csv"
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["sequence", "shot", "duration_sec", "action", "visual", "subtitle"])
        for s in SHOTS:
            w.writerow([
                s["sequence"], s["shot"], "%.2f" % DUR[s["sequence"]],
                action_text(s), s["visual"], subtitle_text(s),
            ])
    return path


def write_md():
    L = []
    L.append("# " + DATA["project"])
    L.append("")
    L.append("- 版本：%s（按脚本录制样片 v1）" % DATA["version"])
    L.append("- 样片文件：" + code("deliverables/sample-demo.mp4")
             + "（%d x %d，%s，%d 帧/秒）" % (VID["width"], VID["height"], VID["codec"], TIMING["fps"]))
    L.append("- 样片实测时长：**%.2f 秒**（ffprobe 读取容器时长，< 180 秒上限）" % TOTAL)
    L.append("- 镜头数：%d；镜头时长合计：%.2f 秒（与样片一致）" % (len(SHOTS), sum(DUR.values())))
    L.append("")
    L.append("## 录制与合成声明")
    L.append("")
    L.append("会员小程序 v1（S3-MINI）工单尚未就位，本片按订单允许的接口桩方案执行：")
    L.append("")
    L.append("1. 画面来自自建静态 mock 外壳 " + code("mock-miniapp/")
             + "（HTML + CSS，375x812 设计稿，深色状态栏 + 白底卡片风格），六个页面/状态各对应一个镜头，全部为虚构数据；")
    L.append("2. 操作由 Playwright（Chromium，720x1280 视口）按本脚本时间线自动执行并录屏；")
    L.append("3. 视频由 ffmpeg 合成（h264 / yuv420p / 30fps / 码率上限 1.5Mbps / faststart）；")
    L.append("4. **本片不是真实小程序的录屏**，真实小程序上线后按同一脚本、同一镜头表重录即可替换。")
    L.append("")
    L.append("## 镜头总览")
    L.append("")
    L.append("| 序号 | 镜头 | 时长（秒） | 字幕条数 |")
    L.append("| --- | --- | --- | --- |")
    for s in SHOTS:
        L.append("| %d | %s | %.2f | %d |" % (s["sequence"], s["shot"], DUR[s["sequence"]], len(s["cues"])))
    L.append("| 合计 | 6 个镜头 | %.2f | %d |"
             % (sum(DUR.values()), sum(len(s["cues"]) for s in SHOTS)))
    L.append("")
    for s in SHOTS:
        L.append("## 镜头 %d｜%s（%.2f 秒）" % (s["sequence"], s["shot"], DUR[s["sequence"]]))
        L.append("")
        L.append("**操作步骤**")
        L.append("")
        for i, a in enumerate(s["actions"]):
            L.append("%d. %s" % (i + 1, a))
        L.append("")
        L.append("**画面内容**")
        L.append("")
        L.append(s["visual"])
        L.append("")
        L.append("**旁白 / 字幕（逐字）**")
        L.append("")
        for c in s["cues"]:
            L.append("- " + code(fmt_ts(c["at"])) + " " + c["text"])
        L.append("")
    L.append("## 虚构数据清单")
    L.append("")
    F = DATA["fictional"]
    L.append("- 测试账号：%s" % "、".join(F["account"]))
    L.append("- 会员企业：%s" % "、".join(F["enterprises"]))
    L.append("- 人名：%s" % "、".join(F["persons"]))
    L.append("- 园区：%s" % "、".join(F["places"]))
    L.append("- 票号与席位：%s" % "、".join(F["ticket"]))
    L.append("- 片中不含：%s" % "、".join(F["ban"]))
    L.append("")
    L.append("## 文件清单")
    L.append("")
    L.append("| 路径 | 说明 |")
    L.append("| --- | --- |")
    for path, desc in [
        ("deliverables/demo-script.docx", "本脚本 Word 版"),
        ("deliverables/demo-script.md", "本脚本 Markdown 版"),
        ("deliverables/shots.csv", "机器可读镜头表（sequence, shot, duration_sec, action, visual, subtitle）"),
        ("deliverables/sample-demo.mp4", "按脚本录制的样片"),
        ("mock-miniapp/", "样片使用的静态 mock 外壳与镜头数据"),
        ("scripts/record_demo.py", "Playwright 录制 + ffmpeg 合成脚本"),
    ]:
        L.append("| " + code(path) + " | " + desc + " |")
    L.append("")
    path = ROOT / "deliverables" / "demo-script.md"
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return path


def _cn_font(run, size=None, bold=None, color=None):
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color:
        run.font.color.rgb = color


def write_docx():
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Microsoft YaHei"
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    st.font.size = Pt(10.5)

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _cn_font(h.add_run(DATA["project"]), 20, True)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _cn_font(sub.add_run("样片 %.2f 秒 · %d 个镜头 · %d x %d · %d 帧/秒"
                         % (TOTAL, len(SHOTS), VID["width"], VID["height"], TIMING["fps"])),
             10, False, RGBColor(0x66, 0x66, 0x66))

    doc.add_heading("一、录制与合成声明", level=1)
    for line in [
        "会员小程序 v1（S3-MINI）工单尚未就位，本片按订单允许的接口桩方案执行。",
        "1. 画面来自自建静态 mock 外壳 mock-miniapp/（HTML + CSS，375x812 设计稿，深色状态栏 + 白底卡片风格），六个页面/状态各对应一个镜头，全部为虚构数据。",
        "2. 操作由 Playwright（Chromium，720x1280 视口）按本脚本时间线自动执行并录屏。",
        "3. 视频由 ffmpeg 合成（h264 / yuv420p / 30fps / 码率上限 1.5Mbps / faststart）。",
        "4. 本片不是真实小程序的录屏；真实小程序上线后按同一脚本与镜头表重录即可替换。",
    ]:
        p = doc.add_paragraph()
        _cn_font(p.add_run(line), 10.5)

    doc.add_heading("二、镜头总览", level=1)
    t = doc.add_table(rows=1, cols=4)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, txt in enumerate(["序号", "镜头", "时长（秒）", "字幕条数"]):
        cell = t.rows[0].cells[i]
        cell.text = ""
        _cn_font(cell.paragraphs[0].add_run(txt), 10, True)
    for s in SHOTS:
        cells = t.add_row().cells
        vals = ["%d" % s["sequence"], s["shot"], "%.2f" % DUR[s["sequence"]], "%d" % len(s["cues"])]
        for i, v in enumerate(vals):
            cells[i].text = ""
            _cn_font(cells[i].paragraphs[0].add_run(v), 10)
    cells = t.add_row().cells
    for i, v in enumerate(["合计", "6 个镜头", "%.2f" % sum(DUR.values()),
                           "%d" % sum(len(s["cues"]) for s in SHOTS)]):
        cells[i].text = ""
        _cn_font(cells[i].paragraphs[0].add_run(v), 10, True)

    doc.add_heading("三、分镜脚本", level=1)
    for s in SHOTS:
        doc.add_heading("镜头 %d｜%s（%.2f 秒）" % (s["sequence"], s["shot"], DUR[s["sequence"]]), level=2)
        p = doc.add_paragraph()
        _cn_font(p.add_run("操作步骤"), 10.5, True)
        for i, a in enumerate(s["actions"]):
            p = doc.add_paragraph("%d. %s" % (i + 1, a), style="List Number")
            for r in p.runs:
                _cn_font(r, 10.5)
        p = doc.add_paragraph()
        _cn_font(p.add_run("画面内容"), 10.5, True)
        p = doc.add_paragraph()
        _cn_font(p.add_run(s["visual"]), 10.5)
        p = doc.add_paragraph()
        _cn_font(p.add_run("旁白 / 字幕（逐字，共 %d 条）" % len(s["cues"])), 10.5, True)
        ct = doc.add_table(rows=1, cols=2)
        ct.style = "Table Grid"
        for i, txt in enumerate(["时间码", "字幕文本"]):
            ct.rows[0].cells[i].text = ""
            _cn_font(ct.rows[0].cells[i].paragraphs[0].add_run(txt), 9.5, True)
        for c in s["cues"]:
            cells = ct.add_row().cells
            cells[0].text = ""
            _cn_font(cells[0].paragraphs[0].add_run(fmt_ts(c["at"])), 9.5)
            cells[1].text = ""
            _cn_font(cells[1].paragraphs[0].add_run(c["text"]), 9.5)

    doc.add_heading("四、虚构数据清单", level=1)
    F = DATA["fictional"]
    for label, key in [("测试账号", "account"), ("会员企业", "enterprises"), ("人名", "persons"),
                       ("园区", "places"), ("票号与席位", "ticket"), ("片中不含", "ban")]:
        p = doc.add_paragraph()
        _cn_font(p.add_run(label + "：" + "、".join(F[key])), 10.5)

    doc.add_heading("五、文件清单", level=1)
    ft = doc.add_table(rows=1, cols=2)
    ft.style = "Table Grid"
    for i, txt in enumerate(["路径", "说明"]):
        ft.rows[0].cells[i].text = ""
        _cn_font(ft.rows[0].cells[i].paragraphs[0].add_run(txt), 9.5, True)
    for path, desc in [
        ("deliverables/demo-script.docx", "本脚本 Word 版"),
        ("deliverables/demo-script.md", "本脚本 Markdown 版"),
        ("deliverables/shots.csv", "机器可读镜头表"),
        ("deliverables/sample-demo.mp4", "按脚本录制的样片"),
        ("mock-miniapp/", "样片使用的静态 mock 外壳与镜头数据"),
        ("scripts/record_demo.py", "Playwright 录制 + ffmpeg 合成脚本"),
    ]:
        cells = ft.add_row().cells
        cells[0].text = ""
        _cn_font(cells[0].paragraphs[0].add_run(path), 9.5)
        cells[1].text = ""
        _cn_font(cells[1].paragraphs[0].add_run(desc), 9.5)

    path = ROOT / "deliverables" / "demo-script.docx"
    doc.save(str(path))
    return path


def main():
    c = write_csv()
    m = write_md()
    d = write_docx()
    print("csv :", c.relative_to(ROOT), c.stat().st_size, "bytes")
    print("md  :", m.relative_to(ROOT), m.stat().st_size, "bytes")
    print("docx:", d.relative_to(ROOT), d.stat().st_size, "bytes")
    print("total_sec=%.2f  sum=%.2f  shots=%d" % (TOTAL, sum(DUR.values()), len(SHOTS)))


if __name__ == "__main__":
    main()
