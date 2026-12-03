# AB PLAY DN Backend

This is a starter backend for your own Render Web Service. It extracts metadata and downloads videos only where you own the content or have permission to download it.

## Files
- `app.py` — FastAPI backend
- `requirements.txt` — Python dependencies
- `render.yaml` — Render deployment configuration

## Deploy on Render
1. Create a new GitHub repository, for example `ab-play-dn-backend`.
2. Upload these files to the repository root.
3. In Render, choose **New + → Blueprint** and connect that repository.
   - Or create **New + → Web Service**, select the repository, set Build Command to `pip install -r requirements.txt` and Start Command to `uvicorn app:app --host 0.0.0.0 --port $PORT`.
4. Wait for deployment. Your service URL will look like `https://your-service-name.onrender.com`.
5. Test `https://YOUR-SERVICE.onrender.com/api/server_status`.

## Connect your existing HTML
In your AB PLAY DN HTML, find:

```js
const RENDER_BASE = 'https://fvz.onrender.com';
```

Replace only the URL with your own Render service URL:

```js
const RENDER_BASE = 'https://YOUR-SERVICE.onrender.com';
```

The frontend currently looks for `data.title`, `data.author`, `data.thumbnail`, and `data.files`; this backend returns those fields.

## Important limitations
- Render free services may sleep and have limited CPU, memory, and temporary disk.
- Local media and in-memory task state can disappear when Render restarts or redeploys. This starter is for testing, not reliable long-term hosting.
- The starter limits downloads to 1 GB and does not provide persistent storage.
- Platform changes can cause yt-dlp extraction to stop working; keep yt-dlp updated.
- Download only videos you own or have permission to download, and follow each platform's terms.
- This starter does not bypass private accounts, DRM, login walls, or other access controls.


## YouTube / TikTok quality update
The page now includes Auto, 1080p, 720p, 540p, 480p and 360p choices. A selected size is a maximum target: if the source does not offer that resolution, yt-dlp falls back to the best available lower/compatible format. The backend prefers combining separate video/audio streams and merges to MP4 when FFmpeg is available; it falls back to a compatible single-file format otherwise.

If YouTube responds with a sign-in / bot verification challenge, the service reports the extraction error. Quality settings cannot fix platform access challenges. Some TikTok links may also be unavailable due to region, privacy, or platform restrictions.
