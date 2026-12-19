// Run: npm install && node server.js
// Requirement: yt-dlp installed on the server (pip install -U yt-dlp)
const express = require("express");
const { execFile, spawn } = require("child_process");
const path = require("path");

const app = express();
app.use(express.json({ limit: "10kb" }));
// Alada domain theke HTML chalale CORS lagbe: npm i cors, tarpor app.use(require("cors")({origin:"https://yoursite.com"}));
app.use(express.static(path.join(__dirname, "public")));

// SSRF theke bachte: shudhu TikTok host allow
function validTikTok(u) {
  try {
    const x = new URL(u);
    return (
      ["http:", "https:"].includes(x.protocol) &&
      /(^|\.)tiktok\.com$/i.test(x.hostname)
    );
  } catch { return false; }
}

// Simple rate limit: IP pro minute 10 request
const hits = new Map();
setInterval(() => hits.clear(), 60_000);
function limit(req, res, next) {
  const n = (hits.get(req.ip) || 0) + 1;
  hits.set(req.ip, n);
  if (n > 10) return res.status(429).json({ error: "Onek request, ektu pore chesta korun." });
  next();
}

app.post("/api/info", limit, (req, res) => {
  const url = req.body && req.body.url;
  if (!validTikTok(url)) return res.status(400).json({ error: "Valid TikTok link din." });
  execFile("yt-dlp", ["-J", "--no-playlist", "--", url], { timeout: 30_000, maxBuffer: 10 * 1024 * 1024 }, (err, stdout) => {
    if (err) return res.status(502).json({ error: "Video pawa jayni. Link thik ache ki dekhun." });
    try {
      const j = JSON.parse(stdout);
      res.json({ title: j.title || j.description || "", thumbnail: j.thumbnail || "" });
    } catch {
      res.status(502).json({ error: "Response porte problem hoyeche." });
    }
  });
});

app.get("/api/download", limit, (req, res) => {
  const url = req.query.url;
  if (!validTikTok(url)) return res.status(400).send("Invalid URL");
  res.setHeader("Content-Type", "video/mp4");
  res.setHeader("Content-Disposition", 'attachment; filename="tiktok-video.mp4"');
  const p = spawn("yt-dlp", ["--no-playlist", "-f", "mp4/best", "-o", "-", "--", url]);
  p.stdout.pipe(res);
  p.on("error", () => res.end());
  req.on("close", () => p.kill());
});

app.listen(process.env.PORT || 3000, () => console.log("Running on port " + (process.env.PORT || 3000)));
