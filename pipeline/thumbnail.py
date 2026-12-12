"""Thumbnails: background from Cloudflare Workers AI (FLUX, free daily neurons) + the real channel avatar
composited on top (keeps its identity 1:1) + an optional 2-4 word text layer. Three variants, scored."""
from __future__ import annotations

import base64
import io
import os
import random
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat

from .common import CONFIG, ROOT, TransientError, log, retry

W, H = 1280, 720
CHARCOAL, EMERALD, GOLD, WHITE = (24, 27, 31), (16, 185, 129), (212, 175, 55), (245, 245, 240)
FONT_DIR = ROOT / "brand" / "fonts"

BG_PROMPT = ("Cinematic premium finance education backdrop for a YouTube thumbnail, subtle 'money laboratory' mood: "
             "dark charcoal background, emerald-green rim light, restrained gold highlights, shallow depth of field, "
             "high contrast, simple uncluttered composition, empty space on the left third for a character. "
             "Main visual idea placed right of centre: {metaphor}. Supporting objects: {elements}. "
             "No text, no letters, no numbers, no logos, no watermark, no people, no gaming gear, not childish. "
             "Photorealistic 3D render, 16:9.")


def _font(size: int) -> ImageFont.FreeTypeFont:
    for name in ("Montserrat-ExtraBold.ttf", "Montserrat-Black.ttf"):
        p = FONT_DIR / name
        if p.exists():
            return ImageFont.truetype(str(p), size)
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


@retry(times=3, base_delay=10)
def _cloudflare_image(prompt: str, seed: int) -> Image.Image:
    acc, tok = os.environ["CLOUDFLARE_ACCOUNT_ID"], os.environ["CLOUDFLARE_API_TOKEN"]
    cfg = CONFIG["thumbnail"]
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{cfg['model']}",
                      headers={"Authorization": f"Bearer {tok}"}, timeout=120,
                      json={"prompt": prompt, "steps": cfg["steps"], "seed": seed, "width": 1024, "height": 576})
    if r.status_code == 429 or r.status_code >= 500:
        raise TransientError(f"Cloudflare HTTP {r.status_code}")
    r.raise_for_status()
    data = r.json()
    b64 = data.get("result", {}).get("image")
    if not b64:
        raise RuntimeError(f"Cloudflare returned no image: {str(data)[:200]}")
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


def _procedural_bg(seed: int) -> Image.Image:
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), CHARCOAL)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 48):
        d.line([(x, 0), (x, H)], fill=(34, 38, 43), width=1)
    for y in range(0, H, 48):
        d.line([(0, y), (W, y)], fill=(34, 38, 43), width=1)
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = rnd.randint(700, 950), rnd.randint(250, 420)
    gd.ellipse([cx - 330, cy - 330, cx + 330, cy + 330], fill=(8, 110, 78))
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    img = Image.composite(glow, img, glow.convert("L").point(lambda v: min(255, v * 3)))
    return img


def _avatar() -> Image.Image | None:
    for name in ("avatar_cutout.png", "avatar.png", "avatar.jpg"):
        p = ROOT / "brand" / name
        if p.exists():
            return Image.open(p).convert("RGBA")
    return None


def _place_avatar(img: Image.Image, av: Image.Image) -> None:
    has_alpha = av.getchannel("A").getextrema()[0] < 250
    if has_alpha:  # transparent cut-out: large, bottom-left, with emerald rim glow
        target_h = int(H * 0.95)
        av = av.resize((int(av.width * target_h / av.height), target_h), Image.LANCZOS)
        glow = Image.new("RGBA", av.size, EMERALD + (0,))
        glow.putalpha(av.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.8)))
        x, y = 20, H - target_h + 20
        img.paste(glow, (x, y), glow)
        img.paste(av, (x, y), av)
    else:  # square avatar: big circle with emerald ring
        size = 470
        av = av.resize((size, size), Image.LANCZOS)
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
        ring = Image.new("RGBA", (size + 28, size + 28), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([0, 0, size + 27, size + 27], fill=EMERALD + (255,))
        ring = ring.filter(ImageFilter.GaussianBlur(2))
        x, y = 40, (H - size) // 2 + 10
        img.paste(ring, (x - 14, y - 14), ring)
        img.paste(av, (x, y), mask)


def _draw_text(img: Image.Image, text: str) -> None:
    if not text:
        return
    words = text.upper().split()[:4]
    lines = [" ".join(words[:2]), " ".join(words[2:])] if len(words) > 2 else [" ".join(words)]
    d = ImageDraw.Draw(img)
    size = 118 if len(max(lines, key=len)) <= 9 else 96
    font = _font(size)
    x_right, y = W - 50, 60
    for i, line in enumerate(l for l in lines if l):
        bbox = d.textbbox((0, 0), line, font=font, stroke_width=8)
        x = x_right - (bbox[2] - bbox[0])
        d.text((x, y), line, font=font, fill=GOLD if i == len(lines) - 1 else WHITE,
               stroke_width=8, stroke_fill=(10, 12, 14))
        y += (bbox[3] - bbox[1]) + 14


def _score(img: Image.Image, concept: dict, has_avatar: bool) -> float:
    gray = img.convert("L")
    contrast = ImageStat.Stat(gray).stddev[0]                     # higher = punchier
    br_corner = ImageStat.Stat(gray.crop((W - 260, H - 120, W, H))).stddev[0]  # timestamp area should be calm
    s = min(contrast / 60, 1.5) * 4 + (2 if has_avatar else 0) - min(br_corner / 60, 1) * 1.5
    s += 1 if 0 < len((concept.get("text") or "").split()) <= 4 else 0
    return round(s, 2)


def make_thumbnails(concepts: list[dict], out_dir: Path) -> dict:
    use_cf = bool(os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN"))
    av = _avatar()
    variants = []
    for i, c in enumerate(concepts[: CONFIG["thumbnail"]["variants"]]):
        seed = random.randint(1, 10_000_000)
        try:
            bg = _cloudflare_image(BG_PROMPT.format(metaphor=c.get("metaphor", "a glowing coin under a magnifying glass"),
                                                    elements=", ".join(c.get("elements", [])[:2]) or "a coin"), seed) if use_cf else None
        except Exception as exc:
            log.warning("Cloudflare background failed (%s); using procedural background", exc)
            bg = None
        img = (bg.resize((W, H), Image.LANCZOS) if bg else _procedural_bg(seed)).convert("RGB")
        if av is not None:
            _place_avatar(img, av)
        _draw_text(img, c.get("text", ""))
        path = out_dir / f"thumb_{i + 1}.jpg"
        img.save(path, "JPEG", quality=90)
        variants.append({"file": path.name, "concept": c, "score": _score(img, c, av is not None),
                         "background": "cloudflare" if bg else "procedural"})
    best = max(variants, key=lambda v: v["score"])
    log.info("Thumbnail variants: %s -> chose %s", [(v["file"], v["score"]) for v in variants], best["file"])
    return {"variants": variants, "chosen": best["file"], "avatar_used": av is not None}
