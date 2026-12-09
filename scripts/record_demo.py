
# -*- coding: utf-8 -*-
"""按 mock-miniapp/script-data.json 的镜头时间线，用 Playwright 逐镜头录制，再用 ffmpeg 合成样片。

流程：
  1. 每个镜头一个独立的 Chromium 上下文，record_video_dir 录制 webm（视口 720x1280）；
  2. 按 script-data.json 的 cues（字幕时间点）与下方 ACTIONS（操作时间点）驱动页面；
  3. 片头有 1-5 秒页面加载耗时，按 (实测时长 - 目标时长) 精确裁掉，使每个镜头时长等于脚本时长；
  4. ffmpeg 转 h264 / yuv420p / 30fps / 码率上限 1.5Mbps，concat 合成 deliverables/sample-demo.mp4。
"""
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "mock-miniapp" / "script-data.json").read_text(encoding="utf-8"))
URL = (ROOT / "mock-miniapp" / "index.html").resolve().as_uri()
BUILD = ROOT / "build"
CLIPS = BUILD / "clips"
RAW = BUILD / "raw"
OUT_MP4 = ROOT / "deliverables" / "sample-demo.mp4"
LOG = ROOT / "evidence" / "record-log.txt"
FPS = 30
MAXRATE = "1500k"
LOG_LINES = []


def log(msg):
    LOG_LINES.append(msg)
    print(msg.encode("ascii", "replace").decode("ascii"))


def tool(name):
    """定位 ffmpeg / ffprobe：优先 FFMPEG_DIR，其次 PATH。"""
    exe = name + (".exe" if os.name == "nt" else "")
    env_dir = os.environ.get("FFMPEG_DIR")
    if env_dir:
        cand = Path(env_dir) / exe
        if cand.exists():
            return str(cand)
    found = shutil.which(name) or shutil.which(exe)
    if not found:
        raise SystemExit("找不到 " + name + "，请安装 ffmpeg 并加入 PATH，或设置 FFMPEG_DIR")
    return found


FFMPEG = tool("ffmpeg")
FFPROBE = tool("ffprobe")


def ffprobe_json(path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def duration_of(path):
    return float(ffprobe_json(path)["format"]["duration"])


def transcode(src, dst, seek=None):
    cmd = [FFMPEG, "-y", "-loglevel", "error"]
    if seek is not None:
        cmd += ["-ss", "%.3f" % seek]
    cmd += [
        "-i", str(src), "-an", "-r", str(FPS), "-fps_mode", "cfr",
        "-c:v", "libx264", "-preset", "medium", "-crf", "23",
        "-maxrate", MAXRATE, "-bufsize", "3000k",
        "-pix_fmt", "yuv420p", "-g", "60",
        "-movflags", "+faststart", str(dst),
    ]
    subprocess.run(cmd, check=True)


def concat(parts, dst):
    lst = BUILD / "concat.txt"
    text = "".join("file '" + str(p).replace("'", "'\\''") + "'\n" for p in parts)
    lst.write_text(text, encoding="utf-8")
    cmd = [FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
           "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(dst)]
    subprocess.run(cmd, check=True)


# 操作时间线：绝对秒数（与 cues 合并后按时间排序执行）
ACTIONS = {
    1: [
        (10.6, "click", "#btn-code"),
        (15.2, "click", "#btn-login"),
        (21.0, "click", "#btn-enter"),
    ],
    2: [
        (4.6, "click", "#chip-svc"),
        (7.6, "click", "#chip-all"),
        (9.9, "click", "#res-1"),
        (13.2, "click", "#sheet-res .sheet-close"),
        (14.8, "click", "#fab-publish"),
        (18.6, "click", "#btn-submit-pub"),
        (22.4, "wheel", 420),
    ],
    3: [
        (4.6, "click", "#map-chip-2"),
        (10.2, "click", "#pin-2"),
        (15.2, "click", "#btn-book"),
    ],
    4: [
        (4.2, "click", "#evt-1"),
        (9.8, "click", "#btn-signup"),
        (20.2, "click", "#btn-checkin"),
    ],
    5: [
        (4.6, "wheel", 700),
        (8.6, "wheel", -700),
        (10.2, "click", "#like-1"),
        (15.4, "wheel", 380),
    ],
    6: [
        (4.8, "click", "#btn-send"),
        (14.8, "click", "#btn-send"),
        (19.8, "click", "#btn-send"),
    ],
}


def wait_until(deadline):
    while True:
        left = deadline - time.perf_counter()
        if left <= 0:
            return
        time.sleep(left if left < 0.05 else 0.02)


def do(page, ev):
    kind = ev[0]
    if kind == "cap":
        page.evaluate("([i, t]) => window.APP.setCaption(i, t)", [ev[1], ev[2]])
    elif kind == "click":
        page.click(ev[1], timeout=15000)
    elif kind == "wheel":
        page.mouse.move(360, 640)
        page.mouse.wheel(0, ev[1])
    elif kind == "js":
        page.evaluate(ev[1])
    else:
        raise SystemExit("unknown action: " + kind)


def record_shot(browser, shot, only=None):
    seq = shot["sequence"]
    if only and seq not in only:
        return None
    ctx = browser.new_context(
        viewport={"width": 720, "height": 1280},
        record_video_dir=str(RAW),
        record_video_size={"width": 720, "height": 1280},
        device_scale_factor=1,
        locale="zh-CN",
    )
    page = ctx.new_page()
    page.goto(URL + "?screen=" + shot["screen"], wait_until="load")
    page.wait_for_function("() => window.APP && window.APP.setCaption")

    events = [(float(c["at"]), 0, ("cap", seq, c["text"])) for c in shot["cues"]]
    events += [(float(t), 1, tuple(rest)) for t, rest in
               [(a[0], a[1:]) for a in ACTIONS.get(seq, [])]]
    events.sort(key=lambda e: (e[0], e[1]))

    start = time.perf_counter()
    for t, _pri, ev in events:
        wait_until(start + t)
        do(page, ev)
    wait_until(start + shot["target_sec"])

    video = page.video.path()
    ctx.close()

    clip = CLIPS / ("shot%02d.mp4" % seq)
    transcode(video, clip)
    raw_dur = duration_of(clip)
    head = raw_dur - shot["target_sec"]
    if head > 0.4:
        transcode(video, clip, seek=max(0.0, head - 0.1))
    dur = duration_of(clip)
    log("shot %d  %s  target=%.1fs  clip=%.2fs  trimmed=%.2fs"
        % (seq, shot["shot"], shot["target_sec"], dur, max(0.0, head - 0.1)))
    return {"sequence": seq, "shot": shot["shot"], "file": "build/clips/" + clip.name,
            "duration_sec": round(dur, 2)}


def main():
    only = None
    if len(sys.argv) > 1 and sys.argv[1].startswith("--shots"):
        only = {int(x) for x in sys.argv[2].split(",")} if len(sys.argv) > 2 else None
    for d in (BUILD, CLIPS, RAW):
        d.mkdir(parents=True, exist_ok=True)
    OUT_MP4.parent.mkdir(parents=True, exist_ok=True)

    clips = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--force-device-scale-factor=1", "--hide-scrollbars"])
        try:
            for shot in DATA["shots"]:
                got = record_shot(browser, shot, only)
                if got:
                    clips.append(got)
        finally:
            browser.close()

    if only:
        log("partial run, skip concat")
        return

    concat([CLIPS / ("shot%02d.mp4" % c["sequence"]) for c in clips], OUT_MP4)
    info = ffprobe_json(OUT_MP4)
    stream = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    fmt = info["format"]
    total = float(fmt["duration"])
    summary = {
        "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "viewport": {"width": 720, "height": 1280},
        "fps": FPS,
        "clips": clips,
        "total_sec": round(total, 2),
        "video": {
            "path": "deliverables/sample-demo.mp4",
            "duration_sec": round(total, 3),
            "width": int(stream["width"]),
            "height": int(stream["height"]),
            "codec": stream["codec_name"],
            "pix_fmt": stream["pix_fmt"],
            "bitrate_kbps": round(int(fmt["bit_rate"]) / 1000, 1),
            "size_bytes": int(fmt["size"]),
            "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
        },
    }
    write_summary(summary, info)
    log("total=%.2fs  %dx%d  %s  %.2f Mbps  %.1f MB" % (
        total, summary["video"]["width"], summary["video"]["height"],
        summary["video"]["codec"], summary["video"]["bitrate_kbps"] / 1000,
        summary["video"]["size_bytes"] / 1048576))


def write_summary(summary, info, write_log=True):
    """写 deliverables/timing.json 与 evidence/ 下的 ffprobe 原始输出。"""
    (ROOT / "deliverables" / "timing.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ev = ROOT / "evidence"
    ev.mkdir(exist_ok=True)
    (ev / "ffprobe-sample-demo.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    stream = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    fmt = info["format"]
    probe_txt = subprocess.run(
        [tool("ffprobe"), "-v", "error", "-show_streams", "-show_format",
         str(ROOT / summary["video"]["path"])],
        capture_output=True, text=True, encoding="utf-8").stdout
    key = ["codec_name=%s" % stream["codec_name"], "width=%s" % stream["width"],
           "height=%s" % stream["height"], "pix_fmt=%s" % stream["pix_fmt"],
           "r_frame_rate=%s" % stream["r_frame_rate"],
           "nb_frames=%s" % stream.get("nb_frames"),
           "duration=%s" % fmt["duration"], "size=%s" % fmt["size"],
           "bit_rate=%s" % fmt["bit_rate"]]
    (ev / "ffprobe-sample-demo.txt").write_text(
        probe_txt.rstrip() + "\n\n--- 关键字段 ---\n" + "\n".join(key) + "\n",
        encoding="utf-8")
    if write_log and LOG_LINES:
        LOG.parent.mkdir(exist_ok=True)
        LOG.write_text("\n".join(LOG_LINES) + "\n", encoding="utf-8")


def probe_only():
    """不重录，只按现有 deliverables/sample-demo.mp4 重算 timing.json 与 evidence/。"""
    timing = ROOT / "deliverables" / "timing.json"
    summary = json.loads(timing.read_text(encoding="utf-8"))
    info = ffprobe_json(ROOT / summary["video"]["path"])
    fmt = info["format"]
    stream = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    summary["total_sec"] = round(float(fmt["duration"]), 2)
    summary["video"].update({
        "duration_sec": round(float(fmt["duration"]), 3),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "codec": stream["codec_name"],
        "pix_fmt": stream["pix_fmt"],
        "bitrate_kbps": round(int(fmt["bit_rate"]) / 1000, 1),
        "size_bytes": int(fmt["size"]),
        "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
    })
    write_summary(summary, info, write_log=False)
    log("probe-only: total=%.3fs  %dx%d  %s  %.1f MB" % (
        float(fmt["duration"]), int(stream["width"]), int(stream["height"]),
        stream["codec_name"], int(fmt["size"]) / 1048576))


if __name__ == "__main__":
    if "--probe-only" in sys.argv:
        probe_only()
    else:
        main()
