#!/usr/bin/env python3
"""Offline verifier for the #3009 deliverables.

No browser, no network, no re-recording. Reads the five delivered files and
checks:
  1. SHA-256 of each deliverable against deliverables/SHA256SUMS
  2. container properties of the sample video via ffprobe (skipped when
     ffprobe is unavailable, so the check stays offline and dependency-free)
  3. structure of demo-script.docx (6 shot headings + action/visual/narration
     sections)
  4. structure of shots.csv (6 rows x 6 columns, duration sum within +/-1s of
     the sample video, or of timing.json when ffprobe is missing)

Usage: python scripts/verify_artifacts.py
Exit code: 0 = every check passed, 1 = at least one check failed.
"""

import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DELIVERABLES = ROOT / "deliverables"
MANIFEST = DELIVERABLES / "SHA256SUMS"

EXPECTED = {
    "duration": 150.366016,
    "size": 5904397,
    "width": 720,
    "height": 1280,
    "codec_name": "h264",
}
TOLERANCE_SEC = 1.0
SHOT_SECTIONS = (("操作步骤", "action"), ("画面内容", "visual"), ("旁白", "narration"))


def check(condition, message):
    if condition:
        print("  ok   " + message)
        return True
    print("  FAIL " + message)
    return False


def sha256_of(path):
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def read_manifest():
    entries = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, name = line.split(None, 1)
        entries[name.strip()] = digest
    return entries


def find_ffprobe():
    ffdir = os.environ.get("FFMPEG_DIR")
    if ffdir:
        candidate = Path(ffdir) / ("ffprobe.exe" if os.name == "nt" else "ffprobe")
        if candidate.exists():
            return str(candidate)
    return shutil.which("ffprobe")


def probe_video(path):
    exe = find_ffprobe()
    if not exe:
        return None
    cmd = [
        exe, "-v", "error",
        "-show_entries", "format=duration,size",
        "-show_entries", "stream=width,height,codec_name",
        "-of", "json", str(path),
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(completed.stdout)
    stream = data["streams"][0]
    return {
        "duration": float(data["format"]["duration"]),
        "size": int(data["format"]["size"]),
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "codec_name": stream["codec_name"],
    }


def docx_text(path):
    with zipfile.ZipFile(path) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    return re.sub(r"<[^>]+>", "", xml)


def main():
    failures = 0
    print("[1/4] SHA-256 against " + MANIFEST.name)
    manifest = read_manifest()
    matched = 0
    for name in sorted(manifest):
        path = DELIVERABLES / name
        if not path.exists():
            failures += 1
            print("  FAIL missing " + name)
            continue
        actual = sha256_of(path)
        if actual == manifest[name]:
            matched += 1
            print("  ok   " + name + "  " + str(path.stat().st_size) + " B")
        else:
            failures += 1
            print("  FAIL " + name + " sha256=" + actual)
    print("SHA256 MATCH " + str(matched) + "/" + str(len(manifest)))
    if matched != len(manifest):
        return 1

    print("[2/4] container properties of deliverables/sample-demo.mp4")
    video = DELIVERABLES / "sample-demo.mp4"
    info = probe_video(video)
    if info is None:
        print("  skip ffprobe not found (container checks skipped)")
    else:
        failures += 0 if check(info["codec_name"] == EXPECTED["codec_name"],
                               "codec_name=" + info["codec_name"]) else 1
        failures += 0 if check(info["width"] == EXPECTED["width"] and info["height"] == EXPECTED["height"],
                               "resolution=%dx%d" % (info["width"], info["height"])) else 1
        failures += 0 if check(info["size"] == EXPECTED["size"],
                               "size=" + str(info["size"])) else 1
        failures += 0 if check(abs(info["duration"] - EXPECTED["duration"]) <= 0.1,
                               "duration=%.6f" % info["duration"]) else 1

    print("[3/4] structure of deliverables/demo-script.docx")
    text = docx_text(DELIVERABLES / "demo-script.docx")
    for number in range(1, 7):
        failures += 0 if check(re.search(r"镜头\s*%d(?!\d)" % number, text) is not None,
                               "shot heading " + str(number)) else 1
    for label, display in SHOT_SECTIONS:
        count = text.count(label)
        failures += 0 if check(count == 6, display + " sections=" + str(count)) else 1

    print("[4/4] structure of deliverables/shots.csv")
    with (DELIVERABLES / "shots.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))
    header, body = rows[0], [row for row in rows[1:] if row]
    failures += 0 if check(header == ["sequence", "shot", "duration_sec", "action", "visual", "subtitle"],
                           "header has 6 columns") else 1
    failures += 0 if check(len(body) == 6, "rows=" + str(len(body))) else 1
    failures += 0 if check(all(len(row) == 6 and all(cell.strip() for cell in row) for row in body),
                           "6 rows x 6 non-empty cells") else 1
    total = sum(float(row[2]) for row in body)
    if info is not None:
        reference, source = info["duration"], "ffprobe"
    else:
        timing = json.loads((DELIVERABLES / "timing.json").read_text(encoding="utf-8"))
        reference, source = float(timing["total_sec"]), "timing.json"
    failures += 0 if check(abs(total - reference) <= TOLERANCE_SEC,
                           "sum(duration_sec)=%.2f vs %s %.3f (delta %.3f)"
                           % (total, source, reference, abs(total - reference))) else 1

    if failures:
        print("FAILED: " + str(failures) + " check(s)")
        return 1
    print("OK: artifacts verified offline")
    return 0


if __name__ == "__main__":
    sys.exit(main())
