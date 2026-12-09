"""Long ApeZone video (GitHub Actions): state/video_job.json -> narrated motion-graphics MP4 -> Postey draft.

Built on the vendored adu-motion-video skill (.claude/skills/adu-motion-video): its template project,
Playwright frame renderer, SFX/mix pipeline and exporter (needs FFmpeg 9+). Our extra scenes live in
shorts/video/game_templates.js.

state/video_job.json (written by the daily Claude session):
{
  "video_id": "2026-12-09-gta6-map",            # unique, used for idempotency
  "youtube_title": "...", "description": "...", "tags": "a,b,c",
  "images": {"key": "https://official/press/or/steam/screenshot.jpg", ...},
  "clips": {"key": "https://video.akamai.steamstatic.com/.../dash_h264.mpd", ...},   # official trailers (Steam DASH/HLS/mp4)
     -> any scene may use "clip": "key", "from": <second in that trailer> instead of / besides "image"
  "thumbnail": {"clip": "key", "at": 12.5, "text": "IT'S *HUGE*", "badge": "NEW", "arrow": "right"}  # or "image": "key"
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
    {"text": "...", "scene": {"type": "checklist", "title": "...", "items": ["a", "b"]}},
    {"text": "...", "scene": {"type": "chapter", "label": "PART 2", "title": "...", "clip": "key", "from": 40}}
  ]
}
"""
import base64
import json
import os
import re
import pathlib
import shutil
import subprocess
import sys

import requests

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import pipeline as P  # noqa: E402
from notify import notify, telegram_photo  # noqa: E402

SKILL = P.ROOT / ".claude/skills/adu-motion-video"
PL = [sys.executable, "-X", "utf8", str(SKILL / "scripts/pipeline.py")]
JOB_F = P.ROOT / "state/video_job.json"
GAP = 0.35          # pause between sections (s)
FPS_CLIP = 30
MIN_LEN, MAX_LEN = 180, 480   # owner wants 3-8 minute videos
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


TAG = re.compile(r"\[[^\]]*\]")


def tts(text, out):
    """ElevenLabs TTS with character timestamps -> [(word, start, end)]. Falls back to plain TTS."""
    try:
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{P.VOICE_ID}/with-timestamps",
                          headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                          json={"text": text, "model_id": "eleven_v3"}, timeout=240)
        r.raise_for_status()
        d = r.json()
        out.write_bytes(base64.b64decode(d["audio_base64"]))
        al = d.get("normalized_alignment") or d.get("alignment") or {}
        chars, st, en = al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
        words, cur, ws, we, depth = [], "", None, None, 0
        for c, a, b in zip(chars, st, en):
            if c == "[":
                depth += 1; continue
            if c == "]":
                depth = max(0, depth - 1); continue
            if depth:
                continue
            if c.isspace():
                if cur.strip():
                    words.append((cur.strip(), ws, we))
                cur, ws = "", None
                continue
            cur += c; ws = a if ws is None else ws; we = b
        if cur.strip():
            words.append((cur.strip(), ws, we))
        if words:
            return words
    except Exception as e:  # noqa: BLE001
        print("timestamps TTS failed, falling back:", e)
    P.elevenlabs(text, out)
    plain = TAG.sub("", text).split()
    total, d = sum(len(w) + 1 for w in plain) or 1, dur(out)
    words, acc = [], 0.0
    for w in plain:
        a = acc / total * d; acc += len(w) + 1
        words.append((w, a, acc / total * d))
    return words


def caption_groups(words, max_words=4, max_chars=26):
    """words with absolute times -> caption chunks for the overlay."""
    groups, cur = [], []
    for w in words:
        cur.append(w)
        n = sum(len(x[0]) + 1 for x in cur)
        if len(cur) >= max_words or n >= max_chars or w[0][-1:] in ".,!?;:":
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    out = []
    for i, g in enumerate(groups):
        t1 = groups[i + 1][0][1] if i + 1 < len(groups) else g[-1][2] + .4
        out.append({"t0": round(g[0][1] - .05, 3), "t1": round(min(t1, g[-1][2] + .6), 3),
                    "words": [[re.sub(r"[*_]", "", w), round(a, 3), round(b, 3)] for w, a, b in g]})
    return out


def fetch_clips(clips, folder):
    out = {}
    folder.mkdir(parents=True, exist_ok=True)
    for key, url in (clips or {}).items():
        dst = folder / f"{key}.mp4"
        sh(["yt-dlp", "-q", "--no-playlist", "-f", "bv*[height<=1080][vcodec^=avc]/bv*[height<=1080]/best[height<=1080]",
            "--remux-video", "mp4", "-o", dst, url])
        out[key] = dst
    return out


_CROP = {}


def crop_of(src):
    """Detect letterbox bars once per clip -> 'crop=w:h:x:y,' (or '')."""
    if src not in _CROP:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", "5", "-i", str(src), "-t", "20", "-vf", "cropdetect=24:2:0",
                            "-f", "null", "-"], capture_output=True, text=True)
        m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        _CROP[src] = ""
        if m:
            w, h, x, y = map(int, m[-1])
            if w >= 640 and h >= 300:
                _CROP[src] = f"crop={w}:{h}:{x}:{y},"
    return _CROP[src]


def clip_frames(src, start, seconds, dst):
    dst.mkdir(parents=True, exist_ok=True)
    sh(["ffmpeg", "-loglevel", "error", "-y", "-stream_loop", "-1", "-ss", f"{max(0, start):.2f}", "-i", src,
        "-t", f"{seconds + .5:.2f}", "-an", "-vf",
        f"{crop_of(src)}fps={FPS_CLIP},scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
        "-q:v", "4", dst / "f_%04d.jpg"])
    return len(list(dst.glob("f_*.jpg")))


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


def scene_js(sc, t0, t1, img, video=None):
    kind = sc.get("type", "shot")
    o = {k: v for k, v in sc.items() if k not in ("type", "clip", "from")}
    if video:
        o["video"] = video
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
                        '<script src="templates.js"></script>\n<script src="captions.js"></script>\n<script src="game_templates.js"></script>')
    (proj / "index.html").write_text(html)
    img = fetch_images(job.get("images", {}), proj / "assets")
    clips = fetch_clips(job.get("clips", {}), work / "clips")

    # narration per section -> timeline (+ word timings for captions)
    vo = work / "vo"; vo.mkdir()
    parts, t, scenes, words = [], 0.4, [], []
    for i, sec in enumerate(job["sections"]):
        mp3 = vo / f"{i:03d}.mp3"
        ws = tts(sec["text"], mp3)
        d = dur(mp3)
        parts.append((mp3, t))
        words += [(w, t + a, t + b) for w, a, b in ws]
        t0, t1 = (0 if i == 0 else t), t + d + GAP
        if i == len(job["sections"]) - 1:
            t1 += TAIL          # last scene holds through the end card
        video = None
        sc = sec["scene"]
        if sc.get("clip") in clips:
            n = clip_frames(clips[sc["clip"]], float(sc.get("from", 0)), t1 - t0, proj / "sc" / f"s{i:03d}")
            video = {"dir": f"s{i:03d}", "n": n, "fps": FPS_CLIP}
        scenes.append(scene_js(sc, t0, t1, img, video))
        t = t1
    end = round(t, 2)
    (proj / "captions.js").write_text("window.CAPTIONS = " + json.dumps(caption_groups(words), ensure_ascii=False) + ";\n")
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
    return proj, end, img, clips


THUMB_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:'T';font-weight:100 900;src:url(%(font)s)}
*{margin:0;padding:0;box-sizing:border-box}
body{width:1280px;height:720px;overflow:hidden;background:#000;font-family:'T',sans-serif}
.bg{position:absolute;inset:0;background:url(%(bg)s) center/cover;filter:saturate(1.45) contrast(1.15) brightness(1.05);transform:scale(1.04)}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at 70%% 50%%,transparent 35%%,rgba(0,0,0,.75) 100%%),linear-gradient(90deg,rgba(0,0,0,.75) 0%%,rgba(0,0,0,.15) 55%%,transparent 70%%)}
.txt{position:absolute;left:46px;top:52%%;transform:translateY(-50%%) rotate(-3deg);width:720px;font-weight:900;font-size:%(size)spx;line-height:.98;
  color:#fff;text-transform:uppercase;letter-spacing:-2px;-webkit-text-stroke:10px #000;paint-order:stroke fill;
  text-shadow:0 6px 0 #000,0 12px 30px rgba(0,0,0,.8)}
.txt span{color:#FFD400}
.ava{position:absolute;right:-30px;bottom:-10px;height:700px;filter:drop-shadow(0 0 0 #fff) drop-shadow(6px 0 0 #fff) drop-shadow(-6px 0 0 #fff) drop-shadow(0 -6px 0 #fff) drop-shadow(0 18px 30px rgba(0,0,0,.7));transform:rotate(%(arot2)sdeg)}
.badge{position:absolute;left:46px;top:34px;background:#E0161B;color:#fff;font-weight:900;font-size:58px;padding:6px 26px;border-radius:14px;
  transform:rotate(6deg);border:6px solid #fff;box-shadow:0 10px 30px rgba(0,0,0,.6);text-transform:uppercase}
.arrow{position:absolute;left:560px;bottom:70px;width:300px;height:120px;transform:rotate(%(arot)sdeg);filter:drop-shadow(0 6px 0 #000) drop-shadow(0 10px 20px rgba(0,0,0,.6))}
.ring{position:absolute;left:520px;top:120px;width:300px;height:300px;border:12px solid #E0161B;border-radius:50%%;box-shadow:0 0 0 6px #fff,0 10px 30px rgba(0,0,0,.6)}
.brand{position:absolute;left:46px;bottom:30px;color:#fff;font-weight:900;font-size:28px;letter-spacing:4px;opacity:.9;-webkit-text-stroke:4px #000;paint-order:stroke fill}
</style></head><body><div class="bg"></div><div class="vig"></div>
%(ring)s%(arrow)s%(ava)s<div class="txt">%(text)s</div>%(badge)s<div class="brand">APEZONE</div></body></html>"""
AVATAR_SRC = P.ROOT / "assets/brand/avatar_src.png"
AVATAR = P.ROOT / "assets/brand/avatar_cutout.png"   # channel avatar (ApeZone ape), background removed
ARROW = '<svg class="arrow" viewBox="0 0 300 120"><path d="M10 50 H200 V15 L290 60 L200 105 V70 H10 Z" fill="#E0161B" stroke="#fff" stroke-width="8"/></svg>'


CF_MODEL = os.environ.get("CF_IMAGE_MODEL", "@cf/black-forest-labs/flux-2-klein-4b")
# Owner's thumbnail prompt template (2026-12-09). [VIDEO TOPIC] = thumbnail.topic or the YouTube title.
THUMB_PROMPT = (
    "Create a highly clickable, viral YouTube gaming thumbnail for ApeZone about {topic}.\n\n"
    "Feature a realistic 3D chimpanzee wearing a gaming headset and a blue, white and orange gaming jacket. "
    "Give him a powerful, dramatic emotional reaction matching the video topic{expr}.\n\n"
    "Use cinematic lighting, vibrant colors, extreme contrast, a clear focal point, dynamic composition and a "
    "dramatic gaming-related background.\n\n"
    "Professional gaming creator aesthetic, realistic 3D rendering, premium quality, mobile-friendly composition, "
    "no childish design, no clutter, no text, 16:9 aspect ratio.")
REF_NOTE = ("\n\nReference image 1 is the ApeZone chimpanzee mascot: keep exactly this character (face, fur, black-orange "
            "headset with microphone, jacket). Reference image 2 is a scene from the game: base the background on it. "
            "Put the chimpanzee on the right side and keep the left side free.")


def cloudflare_scene(bg, expression, topic, out):
    """Cloudflare Workers AI (free daily allocation), FLUX.2 klein with reference images. No text in the image."""
    tok = (os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip().removeprefix("Bearer ").strip()
    acc = (os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    if not tok or not acc:
        print("Cloudflare: secrets CLOUDFLARE_API_TOKEN / CLOUDFLARE_ACCOUNT_ID not set")
        return False
    prompt = THUMB_PROMPT.format(topic=topic, expr=f" ({expression})" if expression else "")
    refs = out.parent / "cf_refs"; refs.mkdir(exist_ok=True)
    files = []
    if AVATAR_SRC.exists():
        sh(["ffmpeg", "-loglevel", "error", "-y", "-i", AVATAR_SRC, "-vf", "scale=512:512", refs / "a.jpg"])
        files.append(refs / "a.jpg")
    sh(["ffmpeg", "-loglevel", "error", "-y", "-i", bg, "-vf", "scale=896:504", refs / "b.jpg"])
    files.append(refs / "b.jpg")
    form = [("prompt", (None, prompt + (REF_NOTE if len(files) == 2 else ""))), ("width", (None, "1280")), ("height", (None, "720"))]
    form += [(f"input_image_{i}", (f.name, f.read_bytes(), "image/jpeg")) for i, f in enumerate(files)]
    try:
        r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{CF_MODEL}",
                          headers={"Authorization": f"Bearer {tok}"}, files=form, timeout=240)
        print("cloudflare", r.status_code, r.text[:400] if not r.ok else "")
        r.raise_for_status()
        if r.headers.get("Content-Type", "").startswith("image/"):
            data = r.content
        else:
            res = r.json().get("result") or {}
            data = base64.b64decode(res.get("image") or res.get("images", [""])[0])
        raw = out.with_suffix(".raw")
        raw.write_bytes(data)
        sh(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-vf",
            "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720", "-q:v", "2", out])
        return True
    except Exception as e:  # noqa: BLE001
        print("Cloudflare thumbnail failed:", e)
    return False


GEMINI_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")


def gemini_scene(bg, expression, topic, out, headline=""):
    """Gemini image model: put the ApeZone avatar into the game frame with a fitting expression (no text).
    Needs secret GEMINI_API_KEY. Returns True on success; the HTML overlay adds the text afterwards."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key or not AVATAR.exists():
        return False
    # Owner's fixed prompt template (2026-12-09); the two reference images are added so the mascot and game match.
    prompt = (
        f"Erstelle eine Thumbnail Klickbait-mäßig. Mein Video Titel ist: {topic}\n\n"
        "Format 16:9 (1280x720). Bild 1 ist mein Kanal-Avatar: er muss im Thumbnail zu sehen sein, exakt dieselbe Figur "
        f"(Affe mit schwarz-orangem Headset und blau-weiß-oranger Jacke), groß, mit diesem Gesichtsausdruck: {expression}. "
        "Bild 2 ist eine Szene aus dem Spiel: nutze sie als Hintergrund, heller und kontrastreicher. "
        f"Großer, kurzer englischer Text im Bild, korrekt geschrieben: \"{headline}\". Keine weiteren Texte, keine Wasserzeichen.")
    parts = [{"text": prompt},
             {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(AVATAR.read_bytes()).decode()}},
             {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(bg.read_bytes()).decode()}}]
    try:
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
                          headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                          json={"contents": [{"parts": parts}],
                                "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}},
                          timeout=180)
        print("gemini", r.status_code, r.text[:300] if not r.ok else "")
        r.raise_for_status()
        for part in r.json()["candidates"][0]["content"]["parts"]:
            data = (part.get("inlineData") or part.get("inline_data") or {}).get("data")
            if data:
                raw = out.with_suffix(".raw")
                raw.write_bytes(base64.b64decode(data))
                sh(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-vf",
                    "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720", "-q:v", "2", out])
                return True
    except Exception as e:  # noqa: BLE001
        print("Gemini thumbnail failed, using template avatar:", e)
    return False


def thumbnail(job, img, clips, work):
    spec = job.get("thumbnail") or {}
    if not spec.get("text"):
        return None
    bg = work / "thumb_bg.jpg"
    if spec.get("clip") in clips:
        sh(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(spec.get("at", 5)), "-i", clips[spec["clip"]], "-frames:v", "1",
            "-vf", crop_of(clips[spec["clip"]]) + "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720", "-q:v", "2", bg])
    elif spec.get("image") in img:
        shutil.copy(work / "proj" / img[spec["image"]], bg)
    else:
        return None
    topic = spec.get("topic") or job.get("youtube_title", "")
    expr = spec.get("expression", "")
    ai = False
    if spec.get("avatar", True):
        # 1) Cloudflare (free): AI draws mascot + scene without text, our overlay adds the text
        if cloudflare_scene(bg, expr, topic, work / "thumb_cf.jpg"):
            shutil.copy(work / "thumb_cf.jpg", work / "thumb_ai.jpg")
            bg, ai = work / "thumb_ai.jpg", True
        # 2) Gemini (needs billing): draws the complete thumbnail incl. text
        elif gemini_scene(bg, expr or "shocked and excited, mouth open", topic, work / "thumb_ai.jpg",
                          re.sub(r"[*]", "", spec["text"]).upper()):
            out = work / "thumbnail.png"
            sh(["ffmpeg", "-loglevel", "error", "-y", "-i", work / "thumb_ai.jpg", out])
            return out
    text = re.sub(r"\*(.+?)\*", r"<span>\1</span>", spec["text"].replace("&", "&amp;").replace("<", "&lt;"))
    n = len(re.sub(r"<[^>]+>", "", text))
    html = THUMB_HTML % {
        "font": (SKILL / "assets/fonts/NotoSansSC.ttf").as_uri(), "bg": bg.name, "text": text,
        "size": 150 if n <= 12 else 120 if n <= 20 else 96,
        "badge": f'<div class="badge">{spec["badge"]}</div>' if spec.get("badge") else "",
        "arrow": ARROW if spec.get("arrow") else "", "arot": {"left": 180, "up": -60, "down": 60}.get(spec.get("arrow"), 0),
        "ring": '<div class="ring"></div>' if spec.get("ring") else "",
        "ava": '<img class="ava" src="avatar.png">' if AVATAR.exists() and spec.get("avatar", True) and not ai else "",
        "arot2": spec.get("avatar_tilt", -4)}
    if AVATAR.exists():
        shutil.copy(AVATAR, work / "avatar.png")
    page = work / "thumb.html"
    page.write_text(html)
    out = work / "thumbnail.png"
    sh(["node", HERE / "thumb.mjs", page, out])
    return out


def thumb_test():
    """Only build + send the thumbnail of the current video_job.json (no TTS, no render, no Postey)."""
    job = json.loads(JOB_F.read_text())
    work = P.ROOT / "work/thumbtest"
    shutil.rmtree(work, ignore_errors=True); (work / "proj/assets").mkdir(parents=True)
    img = fetch_images(job.get("images", {}), work / "proj/assets")
    img = {k: v for k, v in img.items()}
    clips = fetch_clips(job.get("clips", {}), work / "clips")
    out = thumbnail(job, img, clips, work)
    keep = P.ROOT / "output/thumbnails"; keep.mkdir(parents=True, exist_ok=True)
    if out:
        shutil.copy(out, keep / "thumb_test.png")
    if (work / "thumb_ai.jpg").exists():
        shutil.copy(work / "thumb_ai.jpg", keep / "thumb_test_ai_raw.jpg")
    ok = out and telegram_photo(str(out), "🧪 Thumbnail-Test (KI " + ("aktiv" if (work / "thumb_ai.jpg").exists() else "NICHT aktiv – Vorlage benutzt") + ")")
    print("thumbnail", out, ok)


def main():
    if "--thumb-test" in sys.argv:
        return thumb_test()
    job = json.loads(JOB_F.read_text())
    if job.get("done"):
        sys.exit("video job already done")
    need = P.missing("ELEVENLABS_API_KEY", "POSTEY_MCP_KEY")
    if need:
        fail("Es fehlen GitHub-Secrets: " + ", ".join(need))
    work = P.ROOT / "work/video"
    proj, end, img, clips = build(job, work)
    thumb = thumbnail(job, img, clips, work)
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
    if thumb:
        keep = P.ROOT / "output/thumbnails" / f"{job['video_id']}.png"
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(thumb, keep)
    job["done"] = True
    job["duration"] = round(end, 1)
    JOB_F.write_text(json.dumps(job, indent=1, ensure_ascii=False))
    notify(("🧪 TEST – NICHT veröffentlichen, nur ansehen & dann löschen!\n" if job.get("test") else "") +
           f"🎬 Neues ApeZone-Video ({int(end // 60)}:{int(end % 60):02d} min) als Entwurf in Postey "
           f"(Post {post.get('post_id') or post.get('id')}):\n{job['youtube_title']}\n👉 In der Postey-App prüfen und veröffentlichen."
           + ("\n🖼 Thumbnail kommt als nächste Nachricht – nach dem Veröffentlichen in YouTube Studio (App) unter Bearbeiten → Thumbnail hochladen." if thumb else "")
           + (f"\n⚠️ Länge {end / 60:.1f} min liegt außerhalb 3–8 min." if not MIN_LEN <= end <= MAX_LEN else ""))
    if thumb:
        telegram_photo(str(thumb), f"Thumbnail: {job['youtube_title']}")


if __name__ == "__main__":
    main()
