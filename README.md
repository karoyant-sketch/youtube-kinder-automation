# The Money Lab – daily video automation

Cloud pipeline (GitHub Actions, no PC needed): research → topic → script → fact check → voice (Kokoro) →
Remotion video + Short → thumbnail (Cloudflare Workers AI + avatar) → QA gate → scheduled upload (Zernio).

* Status of the last run: [`data/status.json`](data/status.json)
* Published/attempted topics: [`data/history.jsonl`](data/history.jsonl)
* Run logs: [`data/runs/`](data/runs) · Preview frames and thumbnails: [`data/previews/`](data/previews)
* Video files of each run: *Actions → run → Artifacts* (kept 14 days)
* One-time setup: [`docs/SETUP.md`](docs/SETUP.md)
