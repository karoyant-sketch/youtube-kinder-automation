"""Build Remotion props and render the main video (16:9) and the Short (9:16)."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .common import CONFIG, VIDEO, log, save_json


def _stage_assets(run: Path, files: list[str]) -> str:
    """Copy run assets into video/public/run so Remotion's staticFile() can load them."""
    pub = VIDEO / "public" / "run"
    if pub.exists():
        shutil.rmtree(pub)
    pub.mkdir(parents=True)
    for f in files:
        src = run / f
        if src.exists():
            shutil.copy2(src, pub / f)
    return "run"


def build_props(scenes: list[dict], music: str | None, run: Path) -> dict:
    fps = CONFIG["video"]["fps"]
    files = [s["audio"] for s in scenes] + [s["image"] for s in scenes if s.get("image")]
    if music:
        files.append(music)
    _stage_assets(run, files)
    has_avatar = (VIDEO / "public" / "brand" / "avatar.png").exists()
    return {
        "fps": fps,
        "brand": {"name": CONFIG["channel"]["name"], "avatar": "brand/avatar.png" if has_avatar else None},
        "music": f"run/{music}" if music else None,
        "scenes": [{
            "id": s["id"], "type": s["type"], "onScreen": s.get("on_screen", {}),
            "pose": s.get("avatar_pose", "neutral"),
            "audio": f"run/{s['audio']}", "image": f"run/{s['image']}" if s.get("image") else None,
            "imageCredit": s.get("image_credit"),
            "frames": max(int(round(s["duration"] * fps)), fps),
            "captions": s["captions"],
        } for s in scenes],
    }


def render(composition: str, props: dict, out: Path) -> None:
    props_file = out.with_suffix(".props.json")
    save_json(props_file, props)
    cmd = ["npx", "remotion", "render", "src/index.ts", composition, str(out),
           f"--props={props_file}", "--codec=h264", "--crf=20", "--audio-bitrate=192k",
           f"--concurrency={os.environ.get('RENDER_CONCURRENCY', '4')}", "--log=info"]
    if os.environ.get("CHROME_PATH"):
        cmd.append(f"--browser-executable={os.environ['CHROME_PATH']}")
    log.info("Rendering %s -> %s", composition, out.name)
    subprocess.run(cmd, cwd=VIDEO, check=True)


def still(composition: str, props_file: Path, frame: int, out: Path) -> None:
    cmd = ["npx", "remotion", "still", "src/index.ts", composition, str(out),
           f"--props={props_file}", f"--frame={frame}"]
    if os.environ.get("CHROME_PATH"):
        cmd.append(f"--browser-executable={os.environ['CHROME_PATH']}")
    subprocess.run(cmd, cwd=VIDEO, check=True)


def normalize_audio(path: Path) -> None:
    """Bring the final mix to YouTube's reference loudness (-14 LUFS, -1.5 dBTP) without re-encoding video."""
    tmp = path.with_name(path.stem + "_norm.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-c:v", "copy",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(path)
