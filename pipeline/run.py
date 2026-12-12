"""Daily orchestrator: research -> topic -> script -> fact check -> voice -> video -> thumbnail/metadata
-> QA -> upload/schedule -> record. Every step is checkpointed so a retry resumes instead of redoing work.

MODE (env):
  daily         full run, schedules public upload via Zernio
  private_test  full run, uploads PRIVATE via the YouTube Data API (own OAuth app)
  render_test   no publishing; uses the demo script when no LLM key is configured
"""
from __future__ import annotations

import os
import shutil
import sys
import traceback

from . import notify, publish, qa, render, research, script as scr, thumbnail, tts, visuals
from .llm import available as llm_ok
from .common import (CONFIG, DATA, ROOT, VIDEO, QualityStop, history_for, load_checkpoint, load_json, log,
                     run_date, run_dir, save_checkpoint, save_json, setup_logging, upsert_history, write_status)


def step(cp: dict, name: str, fn):
    if cp.get(name):
        log.info("Step %s: resumed from checkpoint", name)
        return cp[name]
    write_status("running", step=name)
    log.info("Step %s: start", name)
    result = fn()
    cp[name] = result if result is not None else True
    save_checkpoint(cp)
    return cp[name]


def main() -> int:
    setup_logging()
    mode = os.environ.get("MODE", "daily")
    date = run_date()
    run = run_dir()
    log.info("The Money Lab pipeline — mode=%s date=%s", mode, date)

    done = history_for(date) or {}
    if mode == "daily" and done.get("main_post_id") and (done.get("short_post_id") or not CONFIG["video"]["make_short"]):
        log.info("Already scheduled for %s; nothing to do.", date)
        write_status("already_done", topic=done.get("topic"))
        return 0

    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and mode in done.get("completed_modes", []):
        log.info("Scheduled %s run for %s already completed; skipping retry slot.", mode, date)
        return 0

    cp = load_checkpoint()
    demo = mode == "render_test" and not llm_ok()
    try:
        # 1-2: research and topic
        if demo:
            d = load_json(ROOT / "config" / "demo_script.json")
            topic = step(cp, "topic", lambda: d["topic"])
            sources = step(cp, "sources", lambda: [s for s in ({"url": u, "text": research.fetch_text(u) or ""}
                                                              for u in d["source_urls"]) if s["text"]])
        else:
            topic = step(cp, "topic", lambda: research.choose_topic(research.gather_signals()))
            sources = step(cp, "sources", lambda: research.collect_sources(topic))
        save_json(run / "topic.json", topic)

        # 3-4: script, humanize, fact check
        if demo:
            script = step(cp, "script", lambda: load_json(ROOT / "config" / "demo_script.json")["script"])
        else:
            script = step(cp, "script", lambda: scr.humanize(scr.write_script(topic, sources)))
            report = step(cp, "factcheck", lambda: scr.fact_check(script, sources))
            save_json(run / "factcheck.json", report)
            scr.enforce_fact_check(report)
        save_json(run / "script.json", script)

        # 5: voice + music
        def voice():
            main = tts.voice_scenes(script["scenes"], run, "main")
            short = tts.voice_scenes(script["short"]["scenes"], run, "short") if CONFIG["video"]["make_short"] else []
            total = sum(s["duration"] for s in main)
            tts.music_bed(total, run / "music.wav")
            return {"main": main, "short": short}
        voiced = step(cp, "voice", voice)

        # 6: visuals + render
        def do_render():
            visuals.fetch_broll(voiced["main"], run)
            props = render.build_props(voiced["main"], "music.wav", run)
            render.render("Main", props, run / "main.mp4")
            render.normalize_audio(run / "main.mp4")
            render.still("Main", run / "main.props.json", 150, run / "preview_main.png")
            out = {"main": "main.mp4"}
            if voiced["short"]:
                sp = render.build_props(voiced["short"], None, run)
                render.render("Short", sp, run / "short.mp4")
                render.normalize_audio(run / "short.mp4")
                render.still("Short", run / "short.props.json", 60, run / "preview_short.png")
                out["short"] = "short.mp4"
            return out
        videos = step(cp, "render", do_render)

        # 7: thumbnail + metadata
        thumbs = step(cp, "thumbnail", lambda: thumbnail.make_thumbnails(script["thumbnail_concepts"], run))
        meta = step(cp, "metadata", lambda: publish.build_metadata(script, voiced["main"], sources))
        short_meta = {**meta, "title": (script["titles"][0][:90] + " #shorts")[:100]}
        save_json(run / "metadata.json", {"main": meta, "short": short_meta, "thumbnails": thumbs})

        # 8: QA gate (blocks publishing on serious problems)
        reports = [qa.check_video(run / videos["main"], "main")]
        if videos.get("short"):
            reports.append(qa.check_video(run / videos["short"], "short"))
        save_json(run / "qa.json", reports)
        qa.gate(reports, qa.check_metadata(meta) if not demo else [])

        # copy previews into the repo so every run is verifiable from git
        prev = DATA / "previews"
        prev.mkdir(exist_ok=True)
        for f in ("preview_main.png", "preview_short.png", thumbs["chosen"]):
            if (run / f).exists():
                shutil.copy2(run / f, prev / f"{date}_{f}")

        # 9: publish
        result = {}
        if mode == "daily":
            result["main"] = publish.zernio_schedule("main", run / videos["main"], run / thumbs["chosen"], meta,
                                                     publish.schedule_time(CONFIG["channel"]["publish_time_main"], date),
                                                     topic.get("playlist"), date)
            if videos.get("short"):
                result["short"] = publish.zernio_schedule("short", run / videos["short"], None, short_meta,
                                                          publish.schedule_time(CONFIG["channel"]["publish_time_short"], date),
                                                          None, date)
        elif mode == "private_test":
            result["main"] = publish.youtube_private_upload(run / videos["main"], run / thumbs["chosen"], meta, date)
        else:
            log.info("render_test: publishing skipped")

        upsert_history(date, topic=topic.get("topic"), angle=topic.get("angle"), playlist=topic.get("playlist"),
                       title=meta["title"], mode=mode, qa=[{k: r[k] for k in ("file", "duration", "lufs")} for r in reports],
                       sources=[s["url"] for s in sources][:8],
                       completed_modes=sorted(set(done.get("completed_modes", [])) | {mode}))
        write_status("success", mode=mode, topic=topic.get("topic"), title=meta["title"], publish=result)
        notify.send(f"✅ The Money Lab {date} ({mode}): {meta['title']}\n{result}")
        return 0

    except QualityStop as exc:
        log.error("QUALITY STOP: %s", exc)
        write_status("quality_stop", reason=str(exc)[:1500])
        notify.send(f"⛔ The Money Lab {date}: not published.\n{exc}\nNext step: check data/status.json and the run log.")
        return 2
    except Exception as exc:
        log.error("FAILED: %s\n%s", exc, traceback.format_exc())
        write_status("failed", error=str(exc)[:1500])
        notify.send(f"❌ The Money Lab {date}: run failed ({type(exc).__name__}: {str(exc)[:300]}). It will retry at the next slot.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
