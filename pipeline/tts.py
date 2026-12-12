"""Voiceover with Kokoro (Apache-2.0, runs on the CPU runner, commercial use allowed), captions, music bed."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

from .common import CONFIG, ROOT, log

MODEL_DIR = ROOT / "models"
SR = 24000
_kokoro = None


def _engine():
    global _kokoro
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(MODEL_DIR / "kokoro-v1.0.onnx"), str(MODEL_DIR / "voices-v1.0.bin"))
    return _kokoro


# ---------- text normalisation so numbers and money are read correctly ----------

def _words(n: float) -> str:
    from num2words import num2words
    if float(n).is_integer():
        return num2words(int(n))
    return num2words(n)


_SCALE = {"k": "thousand", "K": "thousand", "m": "million", "M": "million", "b": "billion", "B": "billion",
          "million": "million", "billion": "billion", "trillion": "trillion", "thousand": "thousand"}


def normalize(text: str) -> str:
    t = text.replace("&", " and ").replace("—", ", ").replace("–", " to ")

    def money(m):
        num = float(m.group(1).replace(",", ""))
        scale = _SCALE.get(m.group(2) or "", "")
        unit = "dollars" if not (num == 1 and not scale) else "dollar"
        return f"{_words(num)} {scale + ' ' if scale else ''}{unit}"

    t = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)\s*(k|K|m|M|b|B|million|billion|trillion|thousand)?\b", money, t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*%", lambda m: f"{_words(float(m.group(1)))} percent", t)
    t = re.sub(r"\b(401)\(k\)", "four oh one K", t)
    t = re.sub(r"\bIRA\b", "I R A", t)
    t = re.sub(r"\bETFs?\b", lambda m: "E T F" + ("s" if m.group(0).endswith("s") else ""), t)
    from num2words import num2words
    t = re.sub(r"\b(?:19|20)\d{2}\b(?![,.]\d)", lambda m: num2words(int(m.group(0)), to="year"), t)
    t = re.sub(r"\b\d[\d,]*(?:\.\d+)?\b", lambda m: _words(float(m.group(0).replace(",", ""))), t)
    return re.sub(r"\s+", " ", t).strip()


def synth(text: str, out: Path) -> float:
    import soundfile as sf
    v = CONFIG["voice"]
    samples, sr = _engine().create(normalize(text), voice=v["voice"], speed=v["speed"], lang=v["lang"])
    pad = np.zeros(int(sr * 0.25), dtype=np.float32)
    audio = np.concatenate([pad, samples.astype(np.float32), pad])
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = audio / peak * 0.89
    sf.write(out, audio, sr)
    return len(audio) / sr


def captions_for(text: str, start: float, duration: float, max_words: int = 6) -> list[dict]:
    """Split narration into short caption chunks timed proportionally to their length."""
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.!?;:,]$", w) and len(cur) >= 3:
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        chunks.append(" ".join(cur))
    lead, tail = 0.25, 0.25
    span = max(duration - lead - tail, 0.5)
    total = sum(len(c) for c in chunks) or 1
    t = start + lead
    out = []
    for c in chunks:
        d = span * len(c) / total
        out.append({"text": c, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    return out


def voice_scenes(scenes: list[dict], out_dir: Path, prefix: str) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    t = 0.0
    for s in scenes:
        wav = out_dir / f"{prefix}_{s['id']}.wav"
        dur = synth(s["narration"], wav)
        s["audio"] = wav.name
        s["duration"] = round(dur, 3)
        s["start"] = round(t, 3)
        s["captions"] = captions_for(s["narration"], 0.0, dur)
        t += dur
    log.info("Voiced %d %s scenes, total %.1fs", len(scenes), prefix, t)
    return scenes


def music_bed(seconds: float, out: Path) -> None:
    """Self-generated, royalty-free ambient pad (no licensing questions)."""
    expr = ("0.05*sin(2*PI*110*t)*(0.6+0.4*sin(2*PI*0.05*t))"
            "+0.035*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.07*t+1))"
            "+0.03*sin(2*PI*220*t)*(0.6+0.4*sin(2*PI*0.03*t+2))"
            "+0.02*sin(2*PI*329.63*t)*(0.5+0.5*sin(2*PI*0.11*t))")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"aevalsrc={expr}:s=48000:d={seconds + 2:.2f}",
                    "-af", "lowpass=f=1200,afade=t=in:d=2,afade=t=out:st=" + f"{max(seconds - 2, 0):.2f}" + ":d=2,volume=0.6",
                    "-ac", "2", str(out)], check=True)
