"""Retention: keep the newest run logs and previews only (production files expire as artifacts after 14 days)."""
from __future__ import annotations

from .common import CONFIG, DATA


def main() -> None:
    keep = CONFIG.get("keep_run_logs", 30)
    for folder, per_run in (("runs", 1), ("previews", 3)):
        d = DATA / folder
        if not d.exists():
            continue
        files = sorted(d.iterdir(), key=lambda p: p.name, reverse=True)
        for old in files[keep * per_run:]:
            old.unlink()
            print("removed", old.name)


if __name__ == "__main__":
    main()
