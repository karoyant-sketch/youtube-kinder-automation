"""Script writing, humanizing and fact checking."""
from __future__ import annotations

import json
import re

from . import llm
from .common import CONFIG, QualityStop, log

SCENE_TYPES = """Scene types and their "on_screen" fields (choose what best visualises the narration):
- hook:        {"headline": "max 6 words", "sub": "max 10 words"}              (avatar appears)
- title:       {"kicker": "max 4 words", "title": "max 8 words"}
- bullets:     {"heading": "", "items": ["max 6 words", ... up to 4]}
- stat:        {"value": "e.g. 3.2%", "label": "max 8 words", "source_label": "e.g. BLS, Nov 2026"}
- compound:    {"label": "max 8 words", "annual_rate": 0.07, "years": 40, "start_age": 25,
                "series": [{"label": "A", "monthly": 200, "start": 0, "stop": 10}, {"label": "B", "monthly": 200, "start": 10, "stop": 40}]}
               (1-2 series; start/stop are years from the beginning; the chart is computed by code; ALWAYS hypothetical.
                Any end balance you mention in narration is checked against the code's math.)
- comparison:  {"left": {"title": "", "points": ["", ""]}, "right": {"title": "", "points": ["", ""]}}
- steps:       {"heading": "", "steps": ["max 7 words", ... up to 5]}
- definition:  {"term": "", "meaning": "max 14 words"}                         (avatar appears)
- bars:        {"heading": "", "unit": "$|%|", "items": [{"label": "", "value": 0}], "source_label": "" or "Hypothetical"}
- broll:       {"caption": "max 8 words"}  plus top-level "broll_query": "2-4 word stock photo search"
- cta:         {"line": "max 10 words"}                                         (avatar appears)
Each scene also has "avatar_pose": one of "neutral","curious","surprised","concerned","confident" (used only where the avatar appears)."""

WRITE_SYSTEM = """You write scripts for "The Money Lab", a faceless YouTube channel that explains money for
{audience}. Voice: a smart friend in a lab coat — calm, precise, warm, a little dry humour. American English.

Hard rules:
- Use ONLY facts and numbers that appear in the SOURCES provided. Every factual or numeric claim goes into
  "claims" with the exact source URL. If you cannot source a number, do not use it.
- Hypothetical examples must be labelled as hypothetical in the narration ("say you invest...") and in claims
  (type "hypothetical"). Never present them as real results. No guaranteed returns, no "risk-free",
  no income promises, no specific buy/sell recommendations. Mention risk where relevant.
- Time-sensitive facts state their date ("as of November 2026").
- No long greetings, no "in today's video", no "smash that like button", no fake suspense, no repetition.
- Explain every technical term in plain words the first time it appears.
- Write numbers the way they should be spoken where ambiguity is possible ("seven percent", "$200 a month").
- Structure: hook (first 15 seconds create curiosity and state the payoff) -> clear promise -> 3-5 sections
  with concrete examples -> short recap -> one short call to action (subscribe or a related question).
Return strict JSON."""

WRITE_USER = """TOPIC: {topic}
ANGLE: {angle}
WHY NOW: {why_now}
TARGET LENGTH: {words_min}-{words_max} spoken words for the main video (about 150 words per minute).

SOURCES (url + extracted text):
{sources}

{scene_types}

Return JSON:
{{
 "titles": ["3 title options, max 70 characters, curiosity without clickbait, must match the video"],
 "recommended_title_index": 0,
 "title_reason": "",
 "scenes": [{{"id": "s1", "type": "hook", "narration": "", "on_screen": {{}}, "avatar_pose": "curious"}}],
 "claims": [{{"text": "", "type": "fact|historical|opinion|hypothetical", "source_url": "url from SOURCES or empty for hypothetical/opinion"}}],
 "description": "2 natural paragraphs for the YouTube description (no hashtags, no links)",
 "tags": ["8-15 tags"],
 "hashtags": ["#2-3 hashtags"],
 "thumbnail_concepts": [{{"emotion": "curiosity|surprise|concern|confidence|discovery", "metaphor": "one clear visual idea", "elements": ["max 2 finance objects"], "text": "2-4 words or empty"}}],
 "short": {{"scenes": [same scene format, 3-5 scenes, total narration 110-140 words, standalone hook in the first sentence, ends with "Full breakdown on the channel."]}}
}}
Give exactly 3 thumbnail concepts with different visual ideas."""

HUMANIZE_SYSTEM = """You are a script editor. Rewrite ONLY the "narration" strings so they sound like a real person
talking, while keeping every fact, number, date, caveat, hypothetical label and source meaning exactly intact.
Remove AI tells: "delve", "dive into", "landscape", "navigate", "unlock", "game-changer", "it's important to note",
"in today's fast-paced world", rule-of-three padding, hollow intensifiers, em-dash overuse, rhetorical
"Here's the thing", stacked questions, moralising endings. Prefer short and medium sentences, contractions,
concrete verbs, the occasional one-word sentence. Do not add new claims. Return the same JSON structure."""

CHECK_SYSTEM = """You are a strict fact checker for a finance education channel. For every claim, decide whether the
cited source text supports it. Also scan the narration for: unsupported numbers, guaranteed or implied returns,
income promises, personalised advice, outdated time-sensitive statements without a date, and misleading framing.
Return strict JSON:
{"claims":[{"text":"","verdict":"supported|unsupported|hypothetical_ok|opinion_ok","note":""}],
 "issues":[{"severity":"high|medium|low","scene_id":"","problem":"","fix":""}],
 "publishable": true}"""


def write_script(topic: dict, sources: list[dict]) -> dict:
    v = CONFIG["video"]
    src_txt = "\n\n".join(f"[{s['url']}]\n{s['text'][:2500]}" for s in sources)
    script = llm.chat(
        WRITE_SYSTEM.format(audience=CONFIG["channel"]["audience"]),
        WRITE_USER.format(topic=topic["topic"], angle=topic.get("angle", ""), why_now=topic.get("why_now", ""),
                          words_min=v["target_minutes_min"] * 150, words_max=v["target_minutes_max"] * 150,
                          sources=src_txt[:16000], scene_types=SCENE_TYPES),
        temperature=0.6,
    )
    validate_structure(script)
    return script


def humanize(script: dict) -> dict:
    slim = {"scenes": script["scenes"], "short": script.get("short", {})}
    out = llm.chat(HUMANIZE_SYSTEM, json.dumps(slim, ensure_ascii=False), temperature=0.5)
    try:
        for orig, new in zip(script["scenes"], out["scenes"]):
            if new.get("narration") and abs(len(new["narration"]) - len(orig["narration"])) < len(orig["narration"]) * 0.5:
                orig["narration"] = new["narration"]
        for orig, new in zip(script.get("short", {}).get("scenes", []), out.get("short", {}).get("scenes", [])):
            if new.get("narration"):
                orig["narration"] = new["narration"]
    except Exception as exc:
        log.warning("Humanize pass skipped: %s", exc)
    return script


def fact_check(script: dict, sources: list[dict]) -> dict:
    src = {s["url"]: s["text"] for s in sources}
    payload = {
        "claims": [{**c, "source_text": src.get(c.get("source_url", ""), "")[:1800]} for c in script["claims"]],
        "narration": [{"scene_id": s["id"], "text": s["narration"]} for s in script["scenes"]],
        "short_narration": [s["narration"] for s in script.get("short", {}).get("scenes", [])],
    }
    payload["computed_values_ground_truth"] = computed_values(script)
    report = llm.chat(CHECK_SYSTEM, json.dumps(payload, ensure_ascii=False)[:24000], temperature=0.1)
    report["unsourced_urls"] = [c.get("source_url") for c in script["claims"]
                                if c.get("type") in ("fact", "historical") and c.get("source_url") not in src]
    return report


def enforce_fact_check(report: dict) -> None:
    high = [i for i in report.get("issues", []) if i.get("severity") == "high"]
    bad = [c for c in report.get("claims", []) if c.get("verdict") == "unsupported"]
    if report.get("unsourced_urls"):
        bad.append({"text": f"facts cite sources that were never fetched: {report['unsourced_urls']}"})
    if high or bad or report.get("publishable") is False:
        raise QualityStop("Fact check failed: " + json.dumps({"high": high, "unsupported": bad}, ensure_ascii=False)[:1500])


def validate_structure(script: dict) -> None:
    allowed = {"hook", "title", "bullets", "stat", "compound", "comparison", "steps", "definition", "bars", "broll", "cta"}
    scenes = script.get("scenes") or []
    if len(scenes) < 8:
        raise QualityStop(f"Script has only {len(scenes)} scenes")
    for i, s in enumerate(scenes):
        s.setdefault("id", f"s{i + 1}")
        if s.get("type") not in allowed:
            s["type"] = "bullets" if isinstance(s.get("on_screen", {}).get("items"), list) else "broll"
            s.setdefault("broll_query", "money finance")
        s.setdefault("on_screen", {})
        if not s.get("narration", "").strip():
            raise QualityStop(f"Scene {s['id']} has no narration")
    words = sum(len(s["narration"].split()) for s in scenes)
    v = CONFIG["video"]
    if words < v["target_minutes_min"] * 150 * 0.8:
        raise QualityStop(f"Script too short: {words} words")
    banned = re.compile(r"\b(guaranteed (returns?|profits?|income)|risk[- ]free|get rich quick|can't lose)\b", re.I)
    negation = re.compile(r"\b(no|not|never|isn't|aren't|nothing|don't|doesn't|without)\b[^.]{0,40}$", re.I)
    for s in scenes + script.get("short", {}).get("scenes", []):
        for m in banned.finditer(s["narration"]):
            if not negation.search(s["narration"][:m.start()]):
                raise QualityStop(f"Banned promise wording in scene {s.get('id')}: {s['narration'][:120]}")
    log.info("Script structure ok: %d scenes, %d words", len(scenes), words)


def series_balances(on: dict) -> list[dict]:
    """Same math as the Remotion chart: monthly deposits, monthly compounding."""
    r = float(on.get("annual_rate", 0.07)) / 12
    years = int(on.get("years", 30))
    out = []
    for ser in on.get("series", []) or [{"label": "", "monthly": on.get("monthly", 100), "start": 0, "stop": years}]:
        bal, path = 0.0, [0.0]
        for m in range(years * 12):
            bal *= 1 + r
            if ser.get("start", 0) * 12 <= m < ser.get("stop", years) * 12:
                bal += float(ser.get("monthly", 0))
            if (m + 1) % 12 == 0:
                path.append(round(bal, 2))
        deposited = float(ser.get("monthly", 0)) * 12 * (min(ser.get("stop", years), years) - ser.get("start", 0))
        out.append({"label": ser.get("label", ""), "final": round(bal), "deposited": round(deposited), "path": path})
    return out


def computed_values(script: dict) -> list[dict]:
    vals = []
    for s in script["scenes"] + script.get("short", {}).get("scenes", []):
        if s.get("type") == "compound":
            for b in series_balances(s.get("on_screen", {})):
                vals.append({"scene": s["id"], "label": b["label"], "final_balance": b["final"], "deposited": b["deposited"]})
    return vals
