# AB PLAY DN — YouTube extraction compatibility update

## What changed
- Installs `yt-dlp[default]`, which includes yt-dlp's EJS support components.
- Installs Deno in the Render build environment; current yt-dlp uses a supported JavaScript runtime for full YouTube extraction.
- Enables IPv4 as a network compatibility fallback.
- Shows a clearer message when YouTube refuses a request with an anti-bot/login check.
- Keeps the existing TikTok/YouTube quality-selection API and frontend.

## Deploy
1. Replace `app.py`, `requirements.txt`, and `render.yaml` in the Render backend repository.
2. Keep `index.html` in the website repository (only replace it if you need the quality-select frontend from this ZIP).
3. Trigger **Manual Deploy → Deploy latest commit** in Render.

## Important limitation
This update improves yt-dlp's YouTube JavaScript extraction support, but it cannot guarantee that YouTube will allow requests from Render's datacenter IP. The `Sign in to confirm you're not a bot` response can still occur for some videos or at some times. Do not commit or share browser cookies, session tokens, or passwords.
