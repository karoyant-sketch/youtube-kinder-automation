"""Metadata assembly and publishing (Zernio for public scheduled uploads, YouTube API for private tests)."""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path

import requests

from .common import CONFIG, TransientError, history_for, log, publish_tz, retry, upsert_history

ZERNIO = "https://zernio.com/api/v1"
DISCLAIMER = ("This video is for education only and is not personalised financial, tax or legal advice. "
              "Investing involves risk, including loss of principal. Hypothetical examples are illustrations, "
              "not predictions or promises. Narration uses a synthetic voice.")

CHAPTER_TYPES = {"title", "definition", "compound", "comparison", "steps", "bars", "stat", "cta"}


def _ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def build_metadata(script: dict, scenes: list[dict], sources: list[dict]) -> dict:
    titles = script["titles"]
    title = titles[int(script.get("recommended_title_index", 0)) % len(titles)][:100]
    chapters = ["0:00 Intro"]
    last = 0.0
    for s in scenes[1:]:
        if s["type"] in CHAPTER_TYPES and s["start"] - last >= 25 and len(chapters) < 12:
            label = (s["on_screen"].get("title") or s["on_screen"].get("heading") or s["on_screen"].get("term")
                     or s["on_screen"].get("label") or "").strip()
            if s["type"] == "cta":
                label = "Recap"
            if label:
                chapters.append(f"{_ts(s['start'])} {label[:60]}")
                last = s["start"]
    cited = list(dict.fromkeys(c["source_url"] for c in script["claims"] if c.get("source_url")))
    cited = [u for u in cited if u in {s["url"] for s in sources}]
    credits = sorted({s["image_credit"] for s in scenes if s.get("image_credit")})
    parts = [script["description"].strip()]
    if len(chapters) >= 3:
        parts.append("Chapters\n" + "\n".join(chapters))
    parts.append("Sources\n" + ("\n".join(f"- {u}" for u in cited) if cited else "- Hypothetical examples only; no external statistics used."))
    if credits:
        parts.append("Image credits\n" + "\n".join(credits))
    parts.append(DISCLAIMER)
    parts.append(" ".join(script.get("hashtags", [])[:3]))
    tags, total = [], 0
    for t in script.get("tags", []):
        if total + len(t) <= 450:
            tags.append(t)
            total += len(t)
    return {"title": title, "title_options": titles, "title_reason": script.get("title_reason", ""),
            "description": "\n\n".join(p for p in parts if p)[:4900], "tags": tags}


def schedule_time(local_hhmm: str, date: str) -> dt.datetime:
    tz = publish_tz()
    h, m = map(int, local_hhmm.split(":"))
    target = dt.datetime.fromisoformat(date).replace(hour=h, minute=m, tzinfo=tz)
    earliest = dt.datetime.now(tz) + dt.timedelta(minutes=CONFIG["publish"]["min_lead_minutes"])
    if target < earliest:
        log.warning("Target %s already too close/past; publishing at %s instead", target, earliest)
        target = earliest.replace(second=0, microsecond=0)
    return target


# ---------------- Zernio ----------------

def _z_headers():
    return {"Authorization": f"Bearer {os.environ['ZERNIO_API_KEY']}"}


@retry(times=3, base_delay=15)
def _z_upload(path: Path, content_type: str) -> str:
    r = requests.post(f"{ZERNIO}/media/presign", headers=_z_headers(), timeout=60,
                      json={"filename": path.name, "contentType": content_type, "size": path.stat().st_size})
    if r.status_code >= 500 or r.status_code == 429:
        raise TransientError(f"presign {r.status_code}")
    r.raise_for_status()
    info = r.json()
    with path.open("rb") as fh:
        up = requests.put(info["uploadUrl"], data=fh, headers={"Content-Type": content_type}, timeout=1800)
    if up.status_code >= 500:
        raise TransientError(f"upload {up.status_code}")
    up.raise_for_status()
    return info["publicUrl"]


def _z_account_id() -> str:
    if os.environ.get("ZERNIO_YOUTUBE_ACCOUNT_ID"):
        return os.environ["ZERNIO_YOUTUBE_ACCOUNT_ID"]
    r = requests.get(f"{ZERNIO}/accounts", headers=_z_headers(), timeout=30)
    r.raise_for_status()
    data = r.json()
    accounts = data.get("accounts", data if isinstance(data, list) else [])
    yt = [a for a in accounts if a.get("platform") == "youtube"]
    if len(yt) != 1:
        raise RuntimeError(f"Expected exactly one YouTube account in Zernio, found {len(yt)}; set ZERNIO_YOUTUBE_ACCOUNT_ID")
    return yt[0].get("_id") or yt[0].get("id")


def _z_playlist_id(account: str, key: str) -> str | None:
    name = CONFIG["playlists"].get(key)
    if not name:
        return None
    try:
        r = requests.get(f"{ZERNIO}/accounts/{account}/youtube-playlists", headers=_z_headers(), timeout=30)
        r.raise_for_status()
        lists = r.json().get("playlists", [])
        for p in lists:
            if p.get("title") == name:
                return p.get("id")
        c = requests.post(f"{ZERNIO}/accounts/{account}/youtube-playlists", headers=_z_headers(), timeout=30,
                          json={"title": name, "privacyStatus": "public"})
        c.raise_for_status()
        return c.json().get("playlist", {}).get("id")
    except Exception as exc:
        log.warning("Playlist handling failed (%s); continuing without playlist", exc)
        return None


def zernio_schedule(kind: str, video: Path, thumb: Path | None, meta: dict, when: dt.datetime,
                    playlist_key: str | None, date: str) -> dict:
    """Idempotent: if a post id for this date+kind is already recorded, do not create another one."""
    existing = (history_for(date) or {}).get(f"{kind}_post_id")
    if existing:
        log.info("%s already scheduled as %s; skipping duplicate upload", kind, existing)
        return {"post_id": existing, "duplicate_prevented": True}
    account = _z_account_id()
    media = {"type": "video", "url": _z_upload(video, "video/mp4")}
    if thumb:
        media["thumbnail"] = _z_upload(thumb, "image/jpeg")
    psd = {"title": meta["title"], "visibility": "public", "categoryId": CONFIG["publish"]["category_id"],
           "madeForKids": CONFIG["publish"]["made_for_kids"],
           "containsSyntheticMedia": CONFIG["publish"]["contains_synthetic_media"]}
    pl = _z_playlist_id(account, playlist_key) if playlist_key else None
    if pl:
        psd["playlistId"] = pl
    body = {"content": meta["description"], "tags": meta["tags"], "mediaItems": [media],
            "platforms": [{"platform": "youtube", "accountId": account, "platformSpecificData": psd}],
            "scheduledFor": when.strftime("%Y-%m-%dT%H:%M:%S"), "timezone": CONFIG["channel"]["publish_timezone"]}
    r = requests.post(f"{ZERNIO}/posts", headers=_z_headers(), json=body, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"Zernio create post {r.status_code}: {r.text[:400]}")
    data = r.json()
    post = data.get("post", data)
    post_id = post.get("_id") or post.get("id")
    upsert_history(date, **{f"{kind}_post_id": post_id, f"{kind}_scheduled_for": when.isoformat()})
    log.info("Zernio %s scheduled for %s (post %s)", kind, when.isoformat(), post_id)
    return {"post_id": post_id, "status": post.get("status")}


# ---------------- YouTube Data API (private test uploads only) ----------------

def _yt_token() -> str:
    r = requests.post("https://oauth2.googleapis.com/token", timeout=30, data={
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})
    if r.status_code != 200:
        raise RuntimeError(f"YouTube token refresh failed ({r.status_code}): re-authorise once. {r.text[:200]}")
    return r.json()["access_token"]


def youtube_private_upload(video: Path, thumb: Path | None, meta: dict, date: str, kind: str = "main") -> dict:
    existing = (history_for(date) or {}).get(f"{kind}_private_video_id")
    if existing:
        return {"video_id": existing, "duplicate_prevented": True}
    tok = _yt_token()
    body = {"snippet": {"title": meta["title"], "description": meta["description"], "tags": meta["tags"],
                        "categoryId": CONFIG["publish"]["category_id"], "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": CONFIG["publish"]["contains_synthetic_media"]}}
    init = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",
                                  "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(body), timeout=60)
    init.raise_for_status()
    with video.open("rb") as fh:
        up = requests.put(init.headers["Location"], data=fh, headers={"Content-Type": "video/mp4"}, timeout=3600)
    up.raise_for_status()
    vid = up.json()["id"]
    upsert_history(date, **{f"{kind}_private_video_id": vid})
    if thumb:
        t = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                          headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"},
                          data=thumb.read_bytes(), timeout=120)
        if t.status_code >= 400:
            log.warning("Thumbnail set failed (%s): %s — custom thumbnails need a phone-verified channel", t.status_code, t.text[:200])
    status = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "status,snippet", "id": vid},
                          headers={"Authorization": f"Bearer {tok}"}, timeout=30).json()
    log.info("Private test upload ok: https://youtu.be/%s status=%s", vid, status.get("items", [{}])[0].get("status"))
    return {"video_id": vid, "status": status.get("items", [{}])[0].get("status")}
