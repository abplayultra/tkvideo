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
    quality: str = "best"

def process_video(task_id: str, url: str, quality: str = "best"):
    task = tasks[task_id]
    try:
        task["status"] = "processing"
        output_template = str(MEDIA_DIR / f"{task_id}.%(ext)s")

        # Prefer a video+audio combination at the requested height. Fall back
        # to a single-file MP4/compatible format if FFmpeg or separate streams
        # are unavailable on the host.
        allowed = {"best": None, "1080": 1080, "720": 720, "540": 540, "480": 480, "360": 360}
        height = allowed.get(str(quality), None)
        if height:
            fmt = (
                f"bestvideo[height<={height}]+bestaudio/"
                f"best[height<={height}][ext=mp4]/"
                f"best[height<={height}]/best"
            )
        else:
            fmt = "bestvideo+bestaudio/best[ext=mp4]/best"
        options = {
            "outtmpl": output_template,
            "format": fmt,
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "restrictfilenames": True,
            "merge_output_format": "mp4",
            "concurrent_fragment_downloads": 4,
            "fragment_retries": 5,
            "retries": 3,
            "extractor_retries": 2,
            "socket_timeout": 20,
            "cachedir": False,
            "max_filesize": 1024 * 1024 * 1024,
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
            "duration": info.get("duration"),
            "quality": quality,
            "resolution": info.get("resolution") or (
                f"{info.get('width')}x{info.get('height')}"
                if info.get("width") and info.get("height") else ""
            ),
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
    host = (payload.url.host or "").lower()
    allowed_host = (
        host == "youtu.be" or host.endswith("youtube.com") or
        host.endswith("youtube-nocookie.com") or
        host == "tiktok.com" or host.endswith(".tiktok.com")
    )
    if not allowed_host:
        raise HTTPException(status_code=400, detail="Only YouTube and TikTok video links are supported.")
    quality = payload.quality if payload.quality in {"best", "1080", "720", "540", "480", "360"} else "best"

    task_id = uuid.uuid4().hex
    tasks[task_id] = {"status": "pending"}
    thread = threading.Thread(target=process_video, args=(task_id, url, quality), daemon=True)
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
