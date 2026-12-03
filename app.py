import os
import re
import uuid
import threading
from pathlib import Path
from typing import Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, HttpUrl
import yt_dlp

APP_DIR = Path(__file__).parent
MEDIA_DIR = APP_DIR / "media"
MEDIA_DIR.mkdir(exist_ok=True)

app = FastAPI(title="AB PLAY DN API", version="1.2.0")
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
    format_id: Optional[str] = None

class FormatsRequest(BaseModel):
    url: HttpUrl


def base_ydl_options():
    return {
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "socket_timeout": 25,
        "force_ipv4": True,
    }


def public_metadata(info):
    author = info.get("uploader") or info.get("channel") or info.get("creator") or info.get("uploader_id") or ""
    return {
        "title": info.get("title") or "Untitled video",
        "author": author,
        "uploader": author,
        "thumbnail": info.get("thumbnail") or "",
        "description": info.get("description") or "",
        "profile_image": info.get("uploader_thumbnail") or info.get("channel_thumbnail") or info.get("author_thumbnail") or info.get("avatar") or "",
        "like_count": info.get("like_count"),
        "comment_count": info.get("comment_count"),
        "view_count": info.get("view_count"),
    }


def available_formats(info):
    """Return one best available choice per resolution, plus audio-only when present."""
    raw = info.get("formats") or []
    video = []
    audio = []
    for f in raw:
        fid = str(f.get("format_id") or "")
        if not fid:
            continue
        vcodec = f.get("vcodec")
        acodec = f.get("acodec")
        if vcodec and vcodec != "none":
            height = f.get("height")
            if not height:
                # Some extractors provide resolution text but no numeric height.
                m = re.search(r"(\d{3,4})p", str(f.get("format_note") or f.get("resolution") or ""), re.I)
                height = int(m.group(1)) if m else None
            if height:
                video.append((int(height), f))
        elif acodec and acodec != "none":
            audio.append(f)

    # Keep the highest-quality format for each resolution.
    best_by_height = {}
    for height, f in video:
        score = (1 if f.get("acodec") and f.get("acodec") != "none" else 0,
                 f.get("tbr") or 0, f.get("filesize") or f.get("filesize_approx") or 0)
        old = best_by_height.get(height)
        if old is None or score > old[0]:
            best_by_height[height] = (score, f)

    result = []
    for height in sorted(best_by_height, reverse=True):
        f = best_by_height[height][1]
        ext = f.get("ext") or "video"
        result.append({
            "format_id": str(f["format_id"]),
            "height": height,
            "label": f"{height}p · {ext.upper()}",
            "ext": ext,
            "has_audio": bool(f.get("acodec") and f.get("acodec") != "none"),
            "filesize": f.get("filesize") or f.get("filesize_approx"),
        })

    if audio:
        af = max(audio, key=lambda f: (f.get("abr") or f.get("tbr") or 0, f.get("filesize") or 0))
        result.append({
            "format_id": str(af["format_id"]),
            "height": 0,
            "label": f"Audio only · {(af.get('ext') or 'audio').upper()}",
            "ext": af.get("ext") or "audio",
            "has_audio": True,
            "filesize": af.get("filesize") or af.get("filesize_approx"),
        })
    return result


def validate_supported_url(url: str):
    if not url.startswith(("https://www.youtube.com/", "https://youtube.com/", "https://m.youtube.com/",
                           "https://youtu.be/", "https://www.tiktok.com/", "https://tiktok.com/",
                           "https://vm.tiktok.com/", "https://vt.tiktok.com/")):
        raise HTTPException(status_code=400, detail="Only supported public YouTube and TikTok URLs are accepted.")


def process_video(task_id: str, url: str, selected_format_id: Optional[str]):
    task = tasks[task_id]
    try:
        task["status"] = "processing"
        output_template = str(MEDIA_DIR / f"{task_id}.%(ext)s")
        opts = base_ydl_options()
        opts.update({
            "outtmpl": output_template,
            "noplaylist": True,
            "merge_output_format": "mp4",
            "max_filesize": 1024 * 1024 * 1024,  # 1 GB safety limit
        })

        info = {}
        if selected_format_id == "best_auto":
            # Preserve the old backend's simple best-available extraction.
            # No cookies, login credentials, or access-control bypass is used.
            opts["format"] = "best[ext=mp4]/best"
        else:
            # Re-check a user-selected format against current public formats.
            with yt_dlp.YoutubeDL(base_ydl_options()) as ydl:
                info = ydl.extract_info(url, download=False)
            choices = available_formats(info)
            choice = next((x for x in choices if x["format_id"] == selected_format_id), None) if selected_format_id else None
            if not choice:
                raise RuntimeError("Selected quality is no longer available. Please check qualities again.")
            if choice["height"] == 0 or choice["has_audio"]:
                opts["format"] = selected_format_id
            else:
                opts["format"] = f"{selected_format_id}+bestaudio/best"

        with yt_dlp.YoutubeDL(opts) as ydl:
            downloaded_info = ydl.extract_info(url, download=True)

        meta = public_metadata(downloaded_info or info)
        candidates = list(MEDIA_DIR.glob(f"{task_id}.*"))
        candidates = [p for p in candidates if p.is_file() and p.suffix.lower() not in {".part", ".ytdl"}]
        if not candidates:
            raise RuntimeError("Download finished but no media file was found.")
        media_path = max(candidates, key=lambda p: p.stat().st_size)
        task["result"] = {
            "status": "completed",
            **meta,
            "files": [{"name": media_path.name, "link": f"/api/media/{media_path.name}"}],
            "direct_link": f"/api/media/{media_path.name}",
            "url": url,
            "selected_quality": (choice["label"] if selected_format_id != "best_auto" else "Best available · automatic"),
        }
        task["status"] = "completed"
    except Exception as exc:
        task["status"] = "failed"
        task["error"] = str(exc)[:700]


@app.get("/")
def root():
    return {"name": "AB PLAY DN API", "status": "online", "version": "1.2.0",
            "endpoints": ["/api/server_status", "/api/formats", "/api/add", "/api/status/{task_id}"]}

@app.get("/api/server_status")
def server_status():
    return {"status": "online"}

@app.post("/api/formats")
def get_formats(payload: FormatsRequest):
    url = str(payload.url)
    validate_supported_url(url)
    try:
        opts = base_ydl_options()
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        choices = available_formats(info)
        if not choices:
            raise HTTPException(status_code=422, detail="No selectable video/audio qualities were found for this link.")
        return {**public_metadata(info), "formats": choices, "status": "ready"}
    except HTTPException:
        raise
    except Exception as exc:
        message = str(exc)
        # Compatibility fallback: keep the former one-step best-available
        # download path selectable when YouTube refuses a metadata-only scan.
        # This does not bypass YouTube restrictions; the subsequent download
        # may still be refused by the source or datacenter IP.
        is_youtube = "youtube.com" in url or "youtu.be" in url
        is_bot_check = (
            "Sign in to confirm" in message
            or "not a bot" in message.lower()
            or "LOGIN_REQUIRED" in message
        )
        if is_youtube and is_bot_check:
            fallback = [{
                "format_id": "best_auto",
                "height": None,
                "label": "Best available · automatic (YouTube fallback)",
                "ext": "mp4",
                "has_audio": True,
                "filesize": None,
            }]
            return {
                "title": "YouTube video", "author": "", "uploader": "",
                "thumbnail": "", "description": "", "profile_image": "",
                "like_count": None, "comment_count": None, "view_count": None,
                "formats": fallback, "status": "ready",
                "notice": "YouTube blocked the quality scan. Best-available fallback selected; download may also be blocked.",
            }
        detail = f"Could not read video qualities: {message[:350]}"
        raise HTTPException(status_code=422, detail=detail)

@app.post("/api/add")
def add_video(payload: AddRequest):
    url = str(payload.url)
    validate_supported_url(url)
    if not payload.format_id:
        raise HTTPException(status_code=400, detail="Choose a video quality first.")
    if not re.fullmatch(r"[A-Za-z0-9_.+-]{1,80}", payload.format_id):
        raise HTTPException(status_code=400, detail="Invalid format selection.")
    task_id = uuid.uuid4().hex
    tasks[task_id] = {"status": "pending"}
    thread = threading.Thread(target=process_video, args=(task_id, url, payload.format_id), daemon=True)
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
    safe_name = Path(filename).name
    path = MEDIA_DIR / safe_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media file not found.")
    return FileResponse(path, filename=safe_name)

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
