"""Optional stock photos for b-roll scenes (Pexels: free, commercial use, no attribution required)."""
from __future__ import annotations

import os
from pathlib import Path

import requests

from .common import log


def fetch_broll(scenes: list[dict], out_dir: Path) -> None:
    key = os.environ.get("PEXELS_API_KEY")
    for s in scenes:
        if s["type"] != "broll":
            continue
        if not key:
            s["type"] = "definition" if s.get("on_screen", {}).get("caption") else "bullets"
            cap = s.get("on_screen", {}).get("caption", "")
            s["on_screen"] = {"term": cap or "In the lab", "meaning": ""} if s["type"] == "definition" else {"heading": cap, "items": []}
            continue
        try:
            r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key}, timeout=20,
                             params={"query": s.get("broll_query", "money"), "orientation": "landscape", "per_page": 3})
            r.raise_for_status()
            photos = r.json().get("photos", [])
            if not photos:
                raise ValueError("no results")
            img = requests.get(photos[0]["src"]["large2x"], timeout=30).content
            name = f"broll_{s['id']}.jpg"
            (out_dir / name).write_bytes(img)
            s["image"] = name
            s["image_credit"] = f"Photo: {photos[0]['photographer']} / Pexels"
        except Exception as exc:
            log.warning("B-roll for %s unavailable (%s); using a graphic instead", s["id"], exc)
            s["type"] = "bullets"
            s["on_screen"] = {"heading": s.get("on_screen", {}).get("caption", ""), "items": []}
