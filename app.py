import os
import re
import requests
import yt_dlp
from flask import Flask, jsonify, request, Response, stream_with_context
from flask_cors import CORS

app = Flask(__name__)
# ফ্রন্টএন্ডের ঠিকানা এখানে দিন (Render-এ ALLOWED_ORIGIN environment variable)
CORS(app, origins=os.environ.get("ALLOWED_ORIGIN", "*"))

TIKTOK_RE = re.compile(r"^https?://([\w-]+\.)*tiktok\.com/", re.I)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"


def extract(url):
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True, "format": "best[ext=mp4]/best"}
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def valid(url):
    return bool(url and TIKTOK_RE.match(url))


@app.get("/")
def health():
    return "ok"


@app.get("/api/info")
def info():
    url = request.args.get("url", "").strip()
    if not valid(url):
        return jsonify(error="সঠিক TikTok লিংক দিন।"), 400
    try:
        d = extract(url)
    except Exception:
        return jsonify(error="ভিডিওটা পাওয়া যায়নি। ভিডিওটা পাবলিক কিনা দেখে নিন।"), 422
    return jsonify(title=d.get("title"), author=d.get("uploader"), thumbnail=d.get("thumbnail"))


@app.get("/api/download")
def download():
    url = request.args.get("url", "").strip()
    if not valid(url):
        return jsonify(error="সঠিক TikTok লিংক দিন।"), 400
    try:
        d = extract(url)
        media_url = d["url"]
        headers = {"User-Agent": UA, "Referer": "https://www.tiktok.com/"}
        headers.update(d.get("http_headers") or {})
        upstream = requests.get(media_url, headers=headers, stream=True, timeout=30)
        upstream.raise_for_status()
    except Exception:
        return jsonify(error="ডাউনলোড করা যায়নি। একটু পরে আবার চেষ্টা করুন।"), 502
    name = f"tiktok_{d.get('id', 'video')}.mp4"
    return Response(
        stream_with_context(upstream.iter_content(chunk_size=64 * 1024)),
        content_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
