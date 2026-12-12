"""Daily topic research from free, traceable sources, plus topic scoring and selection."""
from __future__ import annotations

import datetime as dt
import html
import os
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests

from . import llm
from .common import CONFIG, ROOT, load_json, log, read_history

UA = {"User-Agent": "Mozilla/5.0 (TheMoneyLab research bot; +https://github.com/karoyant-sketch)"}

NEWS_QUERIES = [
    "personal finance", "investing for beginners", "stock market today", "interest rates Fed",
    "inflation consumers", "side hustle", "credit card debt", "student loans", "401k IRA", "small business",
]

# Official / reference sources the script may cite when they were fetched successfully.
REFERENCE_SOURCES = [
    "https://www.investor.gov/introduction-investing/investing-basics",
    "https://www.consumerfinance.gov/consumer-tools/",
    "https://www.federalreserve.gov/monetarypolicy.htm",
    "https://www.bls.gov/cpi/",
]


def _rss_items(url: str, limit: int = 8) -> list[dict]:
    try:
        r = requests.get(url, headers=UA, timeout=25)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as exc:
        log.warning("RSS failed %s: %s", url, exc)
        return []
    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        date = (it.findtext("pubDate") or "").strip()
        src = it.find("source")
        items.append({"title": html.unescape(title), "url": link, "date": date,
                      "outlet": src.text if src is not None else ""})
        if len(items) >= limit:
            break
    return items


def google_news() -> list[dict]:
    out = []
    for q in NEWS_QUERIES:
        url = f"https://news.google.com/rss/search?q={quote_plus(q + ' when:3d')}&hl=en-US&gl=US&ceid=US:en"
        for it in _rss_items(url, 6):
            it["query"] = q
            out.append(it)
    return out


def google_trends() -> list[dict]:
    return _rss_items("https://trends.google.com/trending/rss?geo=US", 20)


def reddit_questions() -> list[dict]:
    out = []
    for sub in ("personalfinance", "povertyfinance", "investing", "sidehustle"):
        try:
            r = requests.get(f"https://www.reddit.com/r/{sub}/top.json?t=week&limit=15", headers=UA, timeout=25)
            r.raise_for_status()
            for c in r.json()["data"]["children"]:
                d = c["data"]
                out.append({"title": d["title"], "url": "https://www.reddit.com" + d["permalink"],
                            "score": d.get("score", 0), "sub": sub})
        except Exception as exc:
            log.warning("Reddit %s unavailable: %s", sub, exc)
    return out


def youtube_competitors(query: str) -> list[dict]:
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return []
    after = (dt.datetime.utcnow() - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = requests.get("https://www.googleapis.com/youtube/v3/search", timeout=25, params={
            "part": "snippet", "q": query, "type": "video", "order": "viewCount", "maxResults": 10,
            "publishedAfter": after, "relevanceLanguage": "en", "key": key})
        r.raise_for_status()
        return [{"title": i["snippet"]["title"], "channel": i["snippet"]["channelTitle"],
                 "url": "https://www.youtube.com/watch?v=" + i["id"]["videoId"]} for i in r.json().get("items", [])]
    except Exception as exc:
        log.warning("YouTube search failed: %s", exc)
        return []


def fetch_text(url: str, max_chars: int = 6000) -> str | None:
    """Fetch a page and return readable text, or None. Used to ground facts."""
    try:
        r = requests.get(url, headers=UA, timeout=25, allow_redirects=True)
        if r.status_code != 200 or "text/html" not in r.headers.get("content-type", ""):
            return None
        t = re.sub(r"(?is)<(script|style|nav|footer|header|noscript).*?</\1>", " ", r.text)
        t = re.sub(r"(?s)<[^>]+>", " ", t)
        t = html.unescape(re.sub(r"\s+", " ", t)).strip()
        return t[:max_chars] if len(t) > 400 else None
    except Exception:
        return None


SELECT_SYSTEM = """You are the research editor of the YouTube channel "The Money Lab" (money, investing,
honest ways to earn, business models and the economy; audience: {audience}; market: {market}).
Pick video topics that help real beginners. Never pick topics that require guaranteed returns,
get-rich-quick promises, specific stock picks, crypto pumps, or personalised financial advice.
Return strict JSON."""

SELECT_USER = """Today is {today}.

SIGNALS (news headlines, trends, audience questions, competitor videos):
{signals}

EVERGREEN BANK (use if signals are weak): {evergreen}

ALREADY PUBLISHED (do not repeat the same angle; a new angle on an old theme is fine):
{published}

PERFORMANCE NOTES (only meaningful when views > 0 and the video is older than 7 days):
{performance}

Propose 5 topic candidates and score each 1-10 on: relevance, demand, competition (10 = little good
competition), sources (10 = official/primary sources exist), feasibility (10 = easy to visualise with
charts, comparisons and simple hypothetical examples). Choose the best overall.

JSON shape:
{{"candidates":[{{"topic":"","angle":"","why_now":"","scores":{{"relevance":0,"demand":0,"competition":0,"sources":0,"feasibility":0}},"total":0,"playlist":"one of {playlists}","source_urls":["urls taken ONLY from the signals above"]}}],
 "chosen_index":0, "reason":""}}"""


def gather_signals() -> dict:
    news, trends, reddit = google_news(), google_trends(), reddit_questions()
    yt = youtube_competitors("personal finance for beginners")
    log.info("Signals: news=%d trends=%d reddit=%d youtube=%d", len(news), len(trends), len(reddit), len(yt))
    return {"news": news, "trends": trends, "reddit": reddit, "youtube": yt}


def choose_topic(signals: dict) -> dict:
    history = read_history()
    published = [f"{h['date']}: {h.get('topic')} ({h.get('angle', '')})" for h in history if h.get("topic")][-60:]
    perf = [f"{h.get('topic')}: views={h.get('views')} likes={h.get('likes')}" for h in history if h.get("views")][-30:]
    evergreen = load_json(ROOT / "config" / "evergreen_topics.json")

    def fmt(items, keys):
        return "\n".join(" | ".join(str(i.get(k, "")) for k in keys) for i in items)

    signals_txt = "\n".join([
        "NEWS:\n" + fmt(signals["news"][:50], ["query", "title", "outlet", "url"]),
        "TRENDS:\n" + fmt(signals["trends"], ["title"]),
        "REDDIT QUESTIONS:\n" + fmt(sorted(signals["reddit"], key=lambda x: -x["score"])[:30], ["sub", "score", "title", "url"]),
        "COMPETITOR VIDEOS (last 30 days, by views):\n" + fmt(signals["youtube"], ["title", "channel"]),
    ])
    ch = CONFIG["channel"]
    result = llm.chat(
        SELECT_SYSTEM.format(audience=ch["audience"], market=ch["market"]),
        SELECT_USER.format(today=dt.date.today().isoformat(), signals=signals_txt[:14000],
                           evergreen="; ".join(evergreen), published="\n".join(published) or "none",
                           performance="\n".join(perf) or "no reliable data yet",
                           playlists=list(CONFIG["playlists"])),
        temperature=0.4,
    )
    cands = result["candidates"]
    chosen = cands[int(result.get("chosen_index", 0))]
    chosen["selection_reason"] = result.get("reason", "")
    chosen["all_candidates"] = cands
    if chosen.get("playlist") not in CONFIG["playlists"]:
        chosen["playlist"] = "money-basics"
    log.info("Topic chosen: %s — %s", chosen["topic"], chosen.get("angle"))
    return chosen


def collect_sources(topic: dict) -> list[dict]:
    """Fetch candidate sources; only successfully fetched pages may be cited."""
    urls = list(dict.fromkeys((topic.get("source_urls") or [])[:6] + REFERENCE_SOURCES))
    sources = []
    for u in urls:
        text = fetch_text(u)
        if text:
            sources.append({"url": u, "text": text})
    log.info("Fetched %d usable sources", len(sources))
    return sources
