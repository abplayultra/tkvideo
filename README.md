# AB PLAY DN Quality Select Compatibility Update (v1.2.0)

## What this update does
- Keeps the quality-selection frontend and real format list when the source allows format extraction.
- If YouTube specifically blocks the metadata-only quality scan with its bot/login check, displays a `Best available · automatic` fallback option.
- The fallback uses the previous backend's `best[ext=mp4]/best` selection behavior.
- Keeps TikTok and the existing profile/engagement metadata display fields.
- Does not use browser cookies, passwords, login sessions, or bypass private/DRM/access controls.

## Important limitation
The fallback is not a fix for YouTube blocking the Render datacenter IP. YouTube may also refuse the actual download request. If that happens, the backend cannot provide the video from that server; use an authorized source/API or a hosting environment that the platform permits.

## Deploy
1. Extract the ZIP.
2. Replace `app.py`, `requirements.txt`, and `render.yaml` in the backend repository.
3. Keep/replace the frontend `index.html` in the website repository with this ZIP's `index.html` so it sends `format_id` to `/api/add`.
4. In Render, deploy the latest commit and wait for `Live`.
5. Check `https://YOUR-SERVICE.onrender.com/` and confirm version `1.2.0`.

Do not upload browser cookies or account credentials. Download only content you own or have permission to download.
