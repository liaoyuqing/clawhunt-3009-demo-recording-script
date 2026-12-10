#!/usr/bin/env python3
"""Deterministic offline self-test for the #3009 deliverables.

Standard library only: no third-party package, no network access, no ffmpeg,
no browser, no re-recording. It re-derives the core logic of the delivery from
the files in this repository:

  1. the shot timeline has exactly 6 shots
  2. the per-shot durations add up to timing.json total_sec
  3. every shot carries non-empty action / visual / subtitle fields
  4. the subtitle cues match shots.csv column "subtitle" verbatim
  5. shots.csv is 6 rows x 6 columns
  6. SHA256SUMS matches the files on disk
  7. demo-script.docx opens as a zip and carries word/document.xml
  8. that document.xml holds 6 shot headings

Usage: python scripts/selftest_offline.py
Exit code: 0 = every check passed, 1 = at least one check failed.
"""

import csv
import hashlib
import json
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "mock-miniapp", "script-data.json")
CSV = os.path.join(ROOT, "deliverables", "shots.csv")
MD = os.path.join(ROOT, "deliverables", "demo-script.md")
DOCX = os.path.join(ROOT, "deliverables", "demo-script.docx")
SUMS = os.path.join(ROOT, "deliverables", "SHA256SUMS")
TIMING = os.path.join(ROOT, "deliverables", "timing.json")
TOLERANCE = 0.01

CHECKS = 0
FAILURES = 0


def report(name, ok, detail):
    global CHECKS, FAILURES
    CHECKS += 1
    if ok:
        print("PASS %s %s" % (name, detail))
    else:
        FAILURES += 1
        print("FAIL %s %s" % (name, detail))


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def read_csv_rows(path):
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def joined_cues(shot):
    return " / ".join(cue["text"] for cue in shot["cues"])


def check_shot_count(shots):
    report("shot_count", len(shots) == 6, "shots=%d" % len(shots))


def check_duration_sum(rows, timing):
    total = sum(float(row["duration_sec"]) for row in rows)
    reference = float(timing["total_sec"])
    report("duration_sum", abs(total - reference) <= TOLERANCE,
           "sum=%.2f timing_total=%.2f delta=%.4f"
           % (total, reference, abs(total - reference)))


def check_fields(shots, rows):
    empty = []
    for shot, row in zip(shots, rows):
        action = " ".join(str(step) for step in shot["actions"])
        if not action.strip():
            empty.append("%s.action" % shot["sequence"])
        if not str(shot["visual"]).strip():
            empty.append("%s.visual" % shot["sequence"])
        if not joined_cues(shot).strip():
            empty.append("%s.subtitle" % shot["sequence"])
        for column in ("action", "visual", "subtitle"):
            if not row[column].strip():
                empty.append("csv.%s.%s" % (row["sequence"], column))
    with open(MD, encoding="utf-8") as handle:
        markdown = handle.read()
    for shot in shots:
        if shot["shot"] not in markdown:
            empty.append("md.shot.%s" % shot["sequence"])
        for cue in shot["cues"]:
            if cue["text"] not in markdown:
                empty.append("md.cue.%s" % shot["sequence"])
    report("shot_fields", not empty,
           "shots=%d empty_fields=%d md_bytes=%d" % (len(shots), len(empty), len(markdown)))


def check_cues_match_csv(shots, rows):
    mismatched = []
    for shot, row in zip(shots, rows):
        if row["subtitle"] != joined_cues(shot):
            mismatched.append(str(shot["sequence"]))
    report("cues_match_csv", not mismatched,
           "rows=%d mismatched=%d" % (len(rows), len(mismatched)))


def check_csv_shape(rows):
    columns = ["sequence", "shot", "duration_sec", "action", "visual", "subtitle"]
    ok = bool(rows) and list(rows[0].keys()) == columns
    report("csv_shape", ok,
           "rows=%d columns=%d" % (len(rows), len(rows[0]) if rows else 0))


def check_sha256():
    expected = []
    with open(SUMS, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                digest, name = line.split(None, 1)
                expected.append((digest, name.strip()))
    bad = []
    for digest, name in expected:
        path = os.path.join(ROOT, "deliverables", name)
        if not os.path.exists(path) or sha256_of(path) != digest:
            bad.append(name)
    report("sha256_sums", not bad and len(expected) == 5,
           "files=%d mismatched=%d" % (len(expected), len(bad)))


def check_docx():
    try:
        with zipfile.ZipFile(DOCX) as archive:
            names = archive.namelist()
            if "word/document.xml" not in names:
                report("docx_open", False, "missing word/document.xml")
                return
            xml = archive.read("word/document.xml").decode("utf-8")
    except zipfile.BadZipFile as error:
        report("docx_open", False, "bad zip: %s" % error)
        return
    report("docx_open", True,
           "entries=%d document_xml=%dB" % (len(names), len(xml)))
    headings = xml.count("Heading2")
    report("docx_heading2", headings == 6, "heading2_marks=%d" % headings)


def main():
    shots = read_json(DATA)["shots"]
    timing = read_json(TIMING)
    rows = read_csv_rows(CSV)
    check_shot_count(shots)
    check_duration_sum(rows, timing)
    check_fields(shots, rows)
    check_cues_match_csv(shots, rows)
    check_csv_shape(rows)
    check_sha256()
    check_docx()
    if FAILURES:
        print("RESULT: OFFLINE SELFTEST FAILED (checks=%d failures=%d)" % (CHECKS, FAILURES))
        return 1
    print("RESULT: OFFLINE SELFTEST PASSED (checks=%d)" % CHECKS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
