"""Automated quality gate before anything is published."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .common import CONFIG, QualityStop, log


def probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def loudness(path: Path) -> float:
    out = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", out)
    return float(m[-1]) if m else -99.0


def black_seconds(path: Path) -> float:
    out = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-vf", "blackdetect=d=1.0:pix_th=0.05", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return sum(float(x) for x in re.findall(r"black_duration:(\d+(?:\.\d+)?)", out))


def check_video(path: Path, kind: str) -> dict:
    info = probe(path)
    dur = float(info["format"]["duration"])
    streams = info["streams"]
    v = next(s for s in streams if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in streams)
    lufs = loudness(path)
    black = black_seconds(path)
    problems = []
    cfg = CONFIG["video"]
    if kind == "main":
        if not (cfg["target_minutes_min"] * 60 * 0.75 <= dur <= cfg["target_minutes_max"] * 60 * 1.4):
            problems.append(f"duration {dur:.0f}s outside target")
        if (v["width"], v["height"]) != (1920, 1080):
            problems.append(f"resolution {v['width']}x{v['height']}")
    else:
        if dur > 60 or (v["width"], v["height"]) != (1080, 1920):
            problems.append(f"short spec wrong: {dur:.0f}s {v['width']}x{v['height']}")
    if not has_audio:
        problems.append("no audio track")
    if not (-17 <= lufs <= -11):
        problems.append(f"loudness {lufs} LUFS out of range")
    if black > 2:
        problems.append(f"{black:.1f}s of black frames")
    report = {"file": path.name, "duration": round(dur, 1), "lufs": lufs, "black_s": black, "problems": problems}
    log.info("QA %s: %s", kind, report)
    return report


def check_metadata(meta: dict) -> list[str]:
    p = []
    if not 10 <= len(meta["title"]) <= 100:
        p.append("title length")
    if len(meta["description"]) > 4900:
        p.append("description too long")
    if sum(len(t) for t in meta["tags"]) > 480:
        p.append("tags too long")
    if re.search(r"guarantee|risk[- ]free|get rich", meta["title"], re.I):
        p.append("promise wording in title")
    if "Sources" not in meta["description"]:
        p.append("description lacks sources")
    return p


def gate(reports: list[dict], meta_problems: list[str]) -> None:
    problems = [f"{r['file']}: {x}" for r in reports for x in r["problems"]] + meta_problems
    if problems:
        raise QualityStop("QA failed: " + "; ".join(problems))
