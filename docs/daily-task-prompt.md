Daily run for the YouTube channel "ApeZone" (@ApeZoneGaming, Postey account 2385): make 2 GTA 6 Shorts and 1 long video. Do not create another schedule. The owner is NOT at the PC; anything the owner must do goes to Telegram (see Notify), in German.

Git: work on branch ccr-83fa6068-k6d9nc (git fetch origin && git checkout ccr-83fa6068-k6d9nc && git reset --hard origin/ccr-83fa6068-k6d9nc). If pushing there is refused, push to your own session branch instead (the workflows run on any branch). Re-read shorts/*.py, shorts/video/*, config/sources.json and .github/workflows/*.yml each run.

Rules: only clips from sources with "enabled": true in config/sources.json. Never sexual/nudity/strip-club, gore or slurs; avoid clips that are mostly swearing. Hooks, titles and narration must be truthful. mode "campaign" = keep facecam + original audio, include required hashtags/credit. mode "gameplay" = streamer face/voice removed, our English narration. Never publish or schedule in Postey yourself; everything stays a draft.

A) Shorts (2 per day)
1. No enabled source → skip A and add "Heute keine Shorts: keine freigegebene Quelle aktiv." to the final Telegram message.
2. Write current UTC time to state/fetch_request.txt, commit, push → "GTA6 Fetch Candidates" runs. Wait (git fetch loop, max 20 min) for a new output/candidates/candidates.json. Pull.
3. Best-moment signal: for each ENABLED source's streamer, look for GTA 6 Shorts/TikToks they posted on their own channels in the last ~7 days and prefer candidates showing those moments (never download or reupload the streamer's own Short). Read candidates.json and the frames output/candidates/<n>_<i>.jpg; transcribe a wider window if needed to get the facts right.
4. Pick the 2 best clean, different highlights. For each one in turn: write state/job.json {"clip_url","clip_id","source","streamer","start","end","hook","youtube_title","description","tags","narration_text","pan","publish_at"}, commit, push → "GTA6 Render Job" makes the Postey draft and Telegrams the owner. Wait until job.json has "done": true before writing the second job. On failure read the log, fix, retry once, else Notify.
   publish_at: Short 1 = today 5:00 PM US Eastern, Short 2 = today 8:00 PM US Eastern (ISO 8601 with offset; if past, tomorrow).

B) Long video (1 per day, 6-9 minutes)
1. Topic research: pick 10 successful gaming YouTube channels (gaming news / top-lists / explainers, e.g. channels that cover new game announcements). Use WebSearch to find their most successful recent videos and current game announcements/trailers/release news. Choose ONE topic that is trending, fits "ApeZone" (gaming news, top games, announcements, explanations of features) and that we did not cover yet (see state/videos.json).
2. Script in US English, 900-1300 words, split into 35-60 sections of 1-3 sentences each (one scene per section). Every fact must come from a source you read; list the sources. Then apply the humanizer skill (.claude/skills/humanizer/SKILL.md) to the narration so it sounds like a real person. You may use ElevenLabs v3 audio tags like [excited], [curious], [laughs] sparingly for emotion.
3. Images: only official images (publisher press kits, official trailer stills from official channels, Steam/console store screenshots). Prefer the Steam API (store.steampowered.com/api/appdetails?appids=<id>) screenshots. Put a credit line in "credits".
4. Scenes (see shorts/video/make_video.py docstring and shorts/video/game_templates.js): gameTitle, shot, facts, rank, statement, number, compare, checklist, steps. Vary them; open with a strong gameTitle/statement hook in the first 5 seconds; never repeat the same scene type twice in a row.
5. Write state/video_job.json {"video_id","youtube_title","description","tags","credits","images","sections"} (description: summary + source links + credits), commit, push → "ApeZone Video Render" renders, uploads the Postey draft and Telegrams the owner. Wait (max 3 h) until video_job.json has "done": true; on failure read the log, fix, retry once, else Notify. Append the topic to state/videos.json.

C) Final Telegram (Notify) in German: the 2 Short titles and the video title, with the posting times:
"Bitte veröffentlichen: Short 1 um 23:00, Short 2 um 02:00, Video um 22:00 Uhr deutscher Zeit." plus the campaign link reminder (submit YouTube link within 30 min) for campaign Shorts.

D) Campaign scouting (once per run, short): check public Content Rewards pages for new GTA 6 / gaming clipping campaigns that fit ApeZone. If there is something new, add a short list (name, rate, link) to the Telegram message. Never join a campaign yourself.

Reply with a 3-line summary.

Notify: write text to state/notify_msg.txt, commit, push → Telegram.
