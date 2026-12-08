"""Long ApeZone video (GitHub Actions): state/video_job.json -> narrated motion-graphics MP4 -> Postey draft.

Built on the vendored adu-motion-video skill (.claude/skills/adu-motion-video): its template project,
Playwright frame renderer, SFX/mix pipeline and exporter (needs FFmpeg 9+). Our extra scenes live in
shorts/video/game_templates.js.

state/video_job.json (written by the daily Claude session):
{
  "video_id": "2026-12-09-gta6-map",            # unique, used for idempotency
  "youtube_title": "...", "description": "...", "tags": "a,b,c",
  "images": {"key": "https://official/press/or/steam/screenshot.jpg", ...},
  "credits": "Images: Rockstar Games (official trailer/press), Steam store",   # optional
  "sections": [
    {"text": "narration for this scene (1-3 sentences)",
     "scene": {"type": "gameTitle", "image": "key", "title": "...", "sub": "...", "chips": ["PS5", "2026"], "kicker": "..."}},
    {"text": "...", "scene": {"type": "shot", "image": "key", "title": "...", "caption": "...", "kicker": "..."}},
    {"text": "...", "scene": {"type": "facts", "image": "key", "title": "...", "items": ["a", "b", "c"]}},
    {"text": "...", "scene": {"type": "rank", "image": "key", "n": 3, "title": "...", "sub": "..."}},
    {"text": "...", "scene": {"type": "statement", "image": "key", "text": "..."}},
    {"text": "...", "scene": {"type": "number", "label": "...", "value": 70, "unit": "%", "sub": "..."}},
    {"text": "...", "scene": {"type": "compare", "left": {"title": "...", "items": []}, "right": {...}, "stamp": "..."}},
    {"text": "...", "scene": {"type": "checklist", "title": "...", "items": ["a", "b"]}}
  ]
}
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import requests

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pipeline as P  # noqa: E402
from notify import notify  # noqa: E402

SKILL = P.ROOT / ".claude/skills/adu-motion-video"
PL = [sys.executable, "-X", "utf8", str(SKILL / "scripts/pipeline.py")]
JOB_F = P.ROOT / "state/video_job.json"
GAP = 0.35          # pause between sections (s)
TAIL = 1.2          # end card hold


def fail(msg):
    notify("⚠️ ApeZone-Video: " + msg)
    sys.exit(1)


def sh(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd)[:300], flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def dur(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], capture_output=True, text=True, check=True).stdout)


def fetch_images(images, assets):
    out = {}
    for key, url in images.items():
        ext = ".png" if url.lower().split("?")[0].endswith(".png") else ".jpg"
        dst = assets / f"{key}{ext}"
        r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0 (ApeZone video bot)"})
        r.raise_for_status()
        if not r.headers.get("Content-Type", "image").startswith("image"):
            raise ValueError(f"{url} is not an image")
        dst.write_bytes(r.content)
        # normalise to 1920x1080-cover JPEG so Chrome never stalls on huge files
        norm = assets / f"{key}.jpg"
        sh(["ffmpeg", "-loglevel", "error", "-y", "-i", dst, "-vf",
            "scale='min(1920,iw)':-2", "-q:v", "3", norm.with_suffix(".n.jpg")])
        norm.with_suffix(".n.jpg").replace(norm)
        if dst != norm:
            dst.unlink(missing_ok=True)
        out[key] = f"assets/{key}.jpg"
    return out


def spread(t0, t1, n, lead=.6, tail=.8):
    if n <= 0:
        return []
    span = max(.1, (t1 - tail) - (t0 + lead))
    return [round(t0 + lead + span * i / max(1, n), 2) for i in range(n)]


def scene_js(sc, t0, t1, img):
    kind = sc.get("type", "shot")
    o = {k: v for k, v in sc.items() if k != "type"}
    o.update(t0=round(t0, 2), t1=round(t1, 2))
    if t0 == 0:
        o["trans"] = None
    if "image" in o:
        o["image"] = img[o["image"]]
    if "cover" in o:
        o["cover"] = img[o["cover"]]
    if kind in ("facts", "checklist"):
        o["items"] = [[s, a] for s, a in zip(o.get("items", []), spread(t0, t1, len(o.get("items", []))))]
    elif kind == "steps":
        o["steps"] = [[s, a] for s, a in zip(o.get("steps", []), spread(t0, t1, len(o.get("steps", []))))]
    elif kind == "number":
        o.setdefault("at", round(t0 + .4, 2)); o.setdefault("bg", "ink")
    elif kind == "compare":
        o.update(leftAt=round(t0 + .3, 2), rightAt=round(t0 + (t1 - t0) * .35, 2), strikeAt=round(t0 + (t1 - t0) * .6, 2))
    elif kind == "quote":
        o.setdefault("at", round(t0 + .2, 2))
    if kind in ("number", "compare", "checklist", "steps", "quote", "point"):
        o.setdefault("cam", "none"); o.setdefault("tag", " ")
    return f"TPL.{kind}({json.dumps(o, ensure_ascii=False)});"


def build(job, work):
    proj = work / "proj"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    sh([*PL, "new", proj])
    shutil.copy(HERE / "game_templates.js", proj / "game_templates.js")
    html = (proj / "index.html").read_text()
    html = html.replace('<script src="templates.js"></script>',
                        '<script src="templates.js"></script>\n<script src="game_templates.js"></script>')
    (proj / "index.html").write_text(html)
    img = fetch_images(job.get("images", {}), proj / "assets")

    # narration per section -> timeline
    vo = work / "vo"; vo.mkdir()
    parts, t, scenes = [], 0.4, []
    for i, sec in enumerate(job["sections"]):
        mp3 = vo / f"{i:03d}.mp3"
        P.elevenlabs(sec["text"], mp3)
        d = dur(mp3)
        parts.append((mp3, t))
        t1 = t + d + GAP
        scenes.append(scene_js(sec["scene"], 0 if i == 0 else t, t1, img))
        t = t1
    end = round(t + TAIL, 2)
    # mix the narration into one 48k stereo voice.wav at the planned offsets
    inputs, chains = [], []
    for n, (mp3, at) in enumerate(parts):
        inputs += ["-i", mp3]
        chains.append(f"[{n}:a]aresample=48000,adelay={int(at * 1000)}|{int(at * 1000)}[a{n}]")
    fc = ";".join(chains) + ";" + "".join(f"[a{n}]" for n in range(len(parts))) + \
        f"amix=inputs={len(parts)}:normalize=0:duration=longest,apad,atrim=0:{end},aformat=channel_layouts=stereo[out]"
    sh(["ffmpeg", "-loglevel", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[out]", "-ar", "48000",
        "-c:a", "pcm_s16le", proj / "voice.wav"])

    cfg = (proj / "config.js").read_text()
    cfg = cfg.replace("brand: 'YOUR BRAND'", "brand: 'APEZONE'").replace("account: '你的账号'", "account: 'ApeZone'")
    cfg = cfg.replace("demo: true", "demo: false").replace("end: 36.0", f"end: {end}")
    cfg = cfg.replace("subtitles: true", "subtitles: false")
    cfg = cfg.replace("labels: ['开场', '论点', '讲解', '收尾'],", "labels: [],").replace("keys: [0, 4, 16, 27, 36],", f"keys: [0, {end}],")
    (proj / "config.js").write_text(cfg)
    # turn off the skill's decorative corner timecode/logo (documented switch, references/output-signature.md)
    (proj / "output-signature.json").write_text(json.dumps({"schema": "adu-output-signature/1", "enabled": False}))
    (proj / "scenes.js").write_text("window.END = CONFIG.end;\n" + "\n".join(scenes) + "\n")
    audio = proj / "audio.py"
    a = audio.read_text()
    a = a.replace("MUSIC = dict(mode='track', path='', offset=None)", "MUSIC = dict(mode='none')")
    audio.write_text(a)
    return proj, end


def main():
    job = json.loads(JOB_F.read_text())
    if job.get("done"):
        sys.exit("video job already done")
    need = P.missing("ELEVENLABS_API_KEY", "POSTEY_MCP_KEY")
    if need:
        fail("Es fehlen GitHub-Secrets: " + ", ".join(need))
    work = P.ROOT / "work/video"
    proj, end = build(job, work)
    stills = os.environ.get("STILLS_ONLY")
    if stills:
        sh([*PL, "stills", proj, ",".join(str(round(end * k / 10, 1)) for k in range(10))])
        return
    env = dict(os.environ, FPS=os.environ.get("FPS", "30"), K=os.environ.get("K", "4"))
    sh([*PL, "audio", proj], env=env)
    sh([*PL, "mix", proj], env=dict(env, VOICE="file"))
    out = work / "video.mp4"
    sh([*PL, "render", proj, out], env=env)
    sh([*PL, "check", out], env=env)

    key = os.environ["POSTEY_MCP_KEY"]
    with open(out, "rb") as f:
        r = requests.post("https://srvr.postey.ai/v1/media/unlinked", headers={"X-API-Key": key},
                          files={"file": ("video.mp4", f, "video/mp4")}, data={"platform": "youtube"}, timeout=1800)
    print("upload", r.status_code, r.text[:300])
    r.raise_for_status()
    up = r.json(); up = up.get("data", up)
    cdn = up.get("cdn_url") or up.get("url") or (up.get("cdn_urls") or [None])[0]
    if not cdn:
        fail(f"Postey-Upload ohne URL: {str(up)[:200]}")
    desc = job.get("description", "")
    if job.get("credits"):
        desc += "\n\n" + job["credits"]
    post = P.Postey(key).call("create_post", {"request": {
        "account_id": P.CFG["postey_account_id"], "platform": "YOUTUBE", "title": f"APZ {job['video_id']}"[:50],
        "idempotency_key": f"apz-{job['video_id']}{job.get('rev', '')}",
        "contents": [{"youtube_title": job["youtube_title"][:100], "text": desc, "media_urls": [cdn],
                      "youtube_tags": job.get("tags", ""), "youtube_category_id": "20", "youtube_made_for_kids": False}]}})
    job["done"] = True
    job["duration"] = round(end, 1)
    JOB_F.write_text(json.dumps(job, indent=1, ensure_ascii=False))
    notify(("🧪 TEST – NICHT veröffentlichen, nur ansehen & dann löschen!\n" if job.get("test") else "") +
           f"🎬 Neues ApeZone-Video ({int(end // 60)}:{int(end % 60):02d} min) als Entwurf in Postey "
           f"(Post {post.get('post_id') or post.get('id')}):\n{job['youtube_title']}\n👉 In der Postey-App prüfen und veröffentlichen.")


if __name__ == "__main__":
    main()
