# Thumbnail prompt template (owner, 2026-12-09)

Used for every long video by `shorts/video/make_video.py` (`THUMB_PROMPT`), generated with Cloudflare Workers AI
(`@cf/black-forest-labs/flux-2-klein-4b`, free daily allocation; secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`).
`[VIDEO TOPIC]` = `thumbnail.topic` or the YouTube title. The avatar (`assets/brand/avatar_src.png`) and a game frame are
sent as reference images. The AI draws no text; headline + badge are overlaid by our renderer. Fallback: avatar cutout template.

```
Create a highly clickable, viral YouTube gaming thumbnail for ApeZone about [VIDEO TOPIC].

Feature a realistic 3D chimpanzee wearing a gaming headset and a blue, white and orange gaming jacket. Give him a powerful, dramatic emotional reaction matching the video topic.

Use cinematic lighting, vibrant colors, extreme contrast, a clear focal point, dynamic composition and a dramatic gaming-related background.

Professional gaming creator aesthetic, realistic 3D rendering, premium quality, mobile-friendly composition, no childish design, no clutter, no text, 16:9 aspect ratio.
```
