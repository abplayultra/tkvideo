# AB PLAY DN - TikTok & YouTube Quality Select

## What's updated
- Added `/api/formats` to inspect publicly available formats before downloading.
- Frontend now shows available resolutions and lets the user choose one.
- Supports available resolutions from low quality through 4K when the source provides them; it does not invent unavailable resolutions.
- Adds audio-only when the extractor reports an audio-only format.
- Selected video-only streams are merged with best available audio using yt-dlp/FFmpeg when needed.
- Keeps the existing profile/title/engagement metadata display when the source extractor provides those fields.

## Deploy
1. Extract this ZIP.
2. Upload/replace `app.py`, `index.html`, `requirements.txt`, `render.yaml`, and `README.md` in the correct GitHub repository.
3. In Render, deploy the updated service.
4. Confirm `/` reports version `1.1.0`.

## Notes
- Only use links and media you own or have permission to download. This does not bypass DRM, private content, login restrictions, or platform access controls.
- The exact choices depend on what YouTube/TikTok makes available to yt-dlp at request time. Some formats may require FFmpeg to merge separate video and audio streams.
- Render free instances may sleep and local files/in-memory task state can be lost on restart. This starter service is not durable storage.
