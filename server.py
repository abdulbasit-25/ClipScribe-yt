"""
Tiny helper backend for index.html.

Setup:
    pip install yt-dlp
    (install ffmpeg too: https://ffmpeg.org)
Run:
    python server.py
Then open http://localhost:8000
"""
import glob
import json
import os
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

PORT = 8000
HERE = os.path.dirname(os.path.abspath(__file__))


class Handler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if u.path == "/api/download":
            url = parse_qs(u.query).get("url", [""])[0]
            host = urlparse(url).netloc.lower()
            if not (host.endswith("facebook.com") or host.endswith("fb.watch") or host.endswith("fb.com")):
                return self._json(400, {"error": "Only Facebook links are allowed."})
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, "video.%(ext)s")
                cmd = [sys.executable, "-m", "yt_dlp", "-f", "mp4/best",
                       "--no-playlist", "-o", out, url]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
                except Exception as e:
                    return self._json(500, {"error": str(e)})
                files = glob.glob(os.path.join(tmp, "video.*"))
                if r.returncode != 0 or not files:
                    err = (r.stderr or "yt-dlp failed").strip().splitlines()[-1]
                    return self._json(502, {"error": err})
                path = files[0]
                size = os.path.getsize(path)
                self.send_response(200)
                self._cors()
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(path, "rb") as f:
                    while chunk := f.read(1 << 20):
                        self.wfile.write(chunk)
            return

        self._json(404, {"error": "Not found"})


if __name__ == "__main__":
    print(f"Open http://localhost:{PORT}")
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
