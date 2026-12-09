
# -*- coding: utf-8 -*-
"""交付自检：镜头数、三列齐全、时长合计与样片一致且 < 180 秒、画面虚构、成片规格。

运行：python -m pytest tests -v
"""
import csv
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "deliverables" / "shots.csv"
MD_PATH = ROOT / "deliverables" / "demo-script.md"
DOCX_PATH = ROOT / "deliverables" / "demo-script.docx"
MP4_PATH = ROOT / "deliverables" / "sample-demo.mp4"
DATA_PATH = ROOT / "mock-miniapp" / "script-data.json"

COLUMNS = ["sequence", "shot", "duration_sec", "action", "visual", "subtitle"]
LIMIT_SEC = 180.0
TOLERANCE_SEC = 1.0
REQUIRED_WIDTH = 720
REQUIRED_HEIGHT = 1280

BRANDS = [
    "阿里巴巴", "腾讯", "字节跳动", "抖音", "华为", "小米", "京东", "美团", "百度",
    "网易", "滴滴", "拼多多", "招商银行", "工商银行", "万科", "碧桂园", "保利地产",
    "链家", "贝壳找房", "顺丰", "海底捞", "星巴克", "瑞幸", "麦当劳", "肯德基",
    "微软", "亚马逊", "特斯拉", "蔚来", "比亚迪", "携程",
]
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def ffprobe_path():
    exe = "ffprobe.exe" if os.name == "nt" else "ffprobe"
    env_dir = os.environ.get("FFMPEG_DIR")
    if env_dir:
        cand = Path(env_dir) / exe
        if cand.exists():
            return str(cand)
    found = shutil.which("ffprobe")
    if not found:
        pytest.skip("ffprobe 不可用：请安装 ffmpeg 或设置 FFMPEG_DIR")
    return found


@pytest.fixture(scope="module")
def probe():
    assert MP4_PATH.exists(), "样片缺失: " + str(MP4_PATH)
    out = subprocess.run(
        [ffprobe_path(), "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(MP4_PATH)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


@pytest.fixture(scope="module")
def rows():
    assert CSV_PATH.exists(), "镜头表缺失: " + str(CSV_PATH)
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_shots_csv_schema(rows):
    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        header = next(csv.reader(f))
    assert header == COLUMNS


def test_six_shots_in_order(rows):
    assert len(rows) == 6
    assert [int(r["sequence"]) for r in rows] == [1, 2, 3, 4, 5, 6]


@pytest.mark.parametrize("idx", range(6))
def test_each_shot_has_action_visual_subtitle(rows, idx):
    row = rows[idx]
    for col in ("action", "visual", "subtitle"):
        assert row[col].strip(), "镜头 %s 的 %s 为空" % (row["sequence"], col)
    assert float(row["duration_sec"]) > 0


def test_duration_sum_equals_video(rows, probe):
    total = float(probe["format"]["duration"])
    total_csv = sum(float(r["duration_sec"]) for r in rows)
    assert abs(total_csv - total) <= TOLERANCE_SEC, (
        "镜头表合计 %.2f 与样片实测 %.2f 相差超过 %.1f 秒" % (total_csv, total, TOLERANCE_SEC))


def test_under_three_minutes(rows, probe):
    total = float(probe["format"]["duration"])
    assert total < LIMIT_SEC, "样片 %.2f 秒超过 180 秒" % total
    assert sum(float(r["duration_sec"]) for r in rows) < LIMIT_SEC


def test_video_spec(probe):
    video = [s for s in probe["streams"] if s["codec_type"] == "video"][0]
    assert video["codec_name"] == "h264"
    assert int(video["width"]) == REQUIRED_WIDTH
    assert int(video["height"]) == REQUIRED_HEIGHT
    assert video["pix_fmt"] == "yuv420p"


def test_no_real_personal_data_or_brand():
    texts = {}
    for p in [
        ROOT / "mock-miniapp" / "index.html",
        ROOT / "mock-miniapp" / "app.js",
        ROOT / "mock-miniapp" / "script-data.json",
        CSV_PATH,
        MD_PATH,
    ]:
        texts[str(p)] = p.read_text(encoding="utf-8")

    from docx import Document
    texts["demo-script.docx"] = "\n".join(p.text for p in Document(str(DOCX_PATH)).paragraphs)

    for name, body in texts.items():
        assert not PHONE_RE.search(body), name + " 出现 11 位手机号"
        assert not EMAIL_RE.search(body), name + " 出现邮箱地址"
        for brand in BRANDS:
            assert brand not in body, name + " 出现真实品牌名: " + brand


def test_subtitles_match_screen_timeline(rows):
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    for shot, row in zip(data["shots"], rows):
        expect = " / ".join(c["text"] for c in shot["cues"])
        assert row["subtitle"] == expect, "镜头 %s 字幕与 mock 页面时间线不一致" % row["sequence"]
        assert row["shot"] == shot["shot"]


def test_docx_has_six_shot_sections(rows):
    from docx import Document
    doc = Document(str(DOCX_PATH))
    heads = [p.text for p in doc.paragraphs if p.style.name == "Heading 2"]
    assert len(heads) == 6
    for i, (head, row) in enumerate(zip(heads, rows), start=1):
        assert head.startswith("镜头 %d" % i)
        assert row["shot"] in head
    body = "\n".join(p.text for p in doc.paragraphs)
    for label in ("操作步骤", "画面内容", "旁白 / 字幕（逐字"):
        assert body.count(label) == 6, label + " 段数不是 6"
