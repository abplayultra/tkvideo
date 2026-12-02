import os
import uuid
import threading
from pathlib import Path
from typing import Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
import yt_dlp

APP_DIR = Path(__file__).parent
MEDIA_DIR = APP_DIR / "media"
MEDIA_DIR.mkdir(exist_ok=True)

app = FastAPI(title="AB PLAY DN API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, replace * with your website origin.
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

tasks: Dict[str, Dict[str, Any]] = {}

class AddRequest(BaseModel):
    url: HttpUrl

def process_video(task_id: str, url: str):
    task = tasks[task_id]
    try:
        task["status"] = "processing"
        output_template = str(MEDIA_DIR / f"{task_id}.%(ext)s")

        # Extract metadata and download a broadly compatible MP4 when available.
        options = {
            "outtmpl": output_template,
            "format": "best[ext=mp4]/best",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "restrictfilenames": True,
            "merge_output_format": "mp4",
            "max_filesize": 1024 * 1024 * 1024,  # 1 GB safety limit
        }

        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=True)

        title = info.get("title") or "Untitled video"
        author = (
            info.get("uploader")
            or info.get("channel")
            or info.get("creator")
            or ""
        )
        thumbnail = info.get("thumbnail") or ""
        description = info.get("description") or ""
        # Optional engagement/profile fields: shown only when the extractor provides them.
        profile_image = (
            info.get("uploader_thumbnail") or info.get("channel_thumbnail")
            or info.get("author_thumbnail") or info.get("avatar") or ""
        )
        like_count = info.get("like_count")
        comment_count = info.get("comment_count")
        view_count = info.get("view_count")

        candidates = list(MEDIA_DIR.glob(f"{task_id}.*"))
        candidates = [p for p in candidates if p.is_file() and p.suffix.lower() not in {".part", ".ytdl"}]
        if not candidates:
            raise RuntimeError("Video download finished but no media file was found.")

        video_path = max(candidates, key=lambda p: p.stat().st_size)
        task["result"] = {
            "status": "completed",
            "title": title,
            "author": author,
            "uploader": author,
            "thumbnail": thumbnail,
            "description": description,
            "profile_image": profile_image,
            "like_count": like_count,
            "comment_count": comment_count,
            "view_count": view_count,
            "files": [{
                "name": video_path.name,
                "link": f"/api/media/{video_path.name}"
            }],
            "direct_link": f"/api/media/{video_path.name}",
            "url": url,
        }
        task["status"] = "completed"
    except Exception as exc:
        task["status"] = "failed"
        task["error"] = str(exc)[:700]

@app.get("/")
def root():
    return {
        "name": "AB PLAY DN API",
        "status": "online",
        "endpoints": ["/api/server_status", "/api/add", "/api/status/{task_id}"]
    }

@app.get("/api/server_status")
def server_status():
    return {"status": "online"}

@app.post("/api/add")
def add_video(payload: AddRequest):
    url = str(payload.url)
    if not url.startswith(("https://www.youtube.com/", "https://youtube.com/",
                           "https://youtu.be/", "https://www.tiktok.com/",
                           "https://tiktok.com/")):
        raise HTTPException(status_code=400, detail="Only supported YouTube and TikTok URLs are accepted.")

    task_id = uuid.uuid4().hex
    tasks[task_id] = {"status": "pending"}
    thread = threading.Thread(target=process_video, args=(task_id, url), daemon=True)
    thread.start()
    return {"task_id": task_id, "status": "pending"}

@app.get("/api/status/{task_id}")
def get_status(task_id: str):
    task = tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found. Render may have restarted.")
    if task["status"] == "completed":
        return task["result"]
    if task["status"] == "failed":
        return {"status": "failed", "error": task.get("error", "Processing failed")}
    return {"status": task["status"]}

@app.get("/api/media/{filename}")
def get_media(filename: str):
    # Only serve files created in this service's media directory.
    safe_name = Path(filename).name
    path = MEDIA_DIR / safe_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media file not found.")
    return FileResponse(path, filename=safe_name)

# Compatibility endpoint for the supplied frontend's proxy URL construction.
# It accepts only this service's own /api/media/ links, not arbitrary remote URLs.
@app.get("/api/proxy_download")
def proxy_download(url: str, name: str = "download.mp4"):
    prefix = "/api/media/"
    if not url.startswith(prefix):
        raise HTTPException(status_code=400, detail="Only files hosted by this AB PLAY server can be downloaded.")
    filename = Path(url[len(prefix):]).name
    path = MEDIA_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media file not found.")
    safe_download_name = Path(name).name or filename
    return FileResponse(path, filename=safe_download_name)
