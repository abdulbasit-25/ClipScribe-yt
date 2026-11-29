"""
ClipScribe helper backend — works with any site yt-dlp supports
(Facebook, YouTube, Instagram, TikTok, X, Vimeo, Reddit, and 1000+ more).

Setup:
    pip install -U yt-dlp
    install ffmpeg (recommended): https://ffmpeg.org
Run:
    python server.py
Then open http://localhost:8000
"""
import glob
import ipaddress
import json
import mimetypes
import os
import socket
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PORT = 8000
HERE = os.path.dirname(os.path.abspath(__file__))


def is_public_http_url(url):
    """Allow http(s) links to public hosts only (blocks localhost / LAN addresses)."""
    try:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname:
            return False
        for info in socket.getaddrinfo(u.hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False
        return True
    except Exception:
        return False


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
            url = parse_qs(u.query).get("url", [""])[0].strip()
            if not is_public_http_url(url):
                return self._json(400, {"error": "Please paste a valid public video link (http/https)."})
            with tempfile.TemporaryDirectory() as tmp:
                out = os.path.join(tmp, "video.%(ext)s")
                cmd = [sys.executable, "-m", "yt_dlp", "-f", "b[ext=mp4]/b/bv*+ba",
                       "--merge-output-format", "mp4", "--no-playlist", "--no-warnings",
                       "--max-filesize", "1500M", "-o", out, url]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
                except Exception as e:
                    return self._json(500, {"error": str(e)})
                files = glob.glob(os.path.join(tmp, "video.*"))
                if r.returncode != 0 or not files:
                    lines = (r.stderr or "yt-dlp failed").strip().splitlines()
                    return self._json(502, {"error": lines[-1] if lines else "yt-dlp failed"})
                path = files[0]
                size = os.path.getsize(path)
                ctype = mimetypes.guess_type(path)[0] or "video/mp4"
                self.send_response(200)
                self._cors()
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(path, "rb") as f:
                    while chunk := f.read(1 << 20):
                        self.wfile.write(chunk)
            return

        self._json(404, {"error": "Not found"})


if __name__ == "__main__":
    print(f"ClipScribe running -> http://localhost:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()