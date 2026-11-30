#!/usr/bin/env python3
"""Serve a built site the way GitHub Pages does, for testing before the DNS switch.

GitHub Pages rules reproduced: /a/b -> a/b.html if it exists; /dir -> 301 /dir/;
/dir/ -> dir/index.html; anything else -> 404 with 404.html; query strings ignored.
Usage: python tools/serve.py [site_dir=public] [port=8080]
"""
import http.server
import os
import sys
import urllib.parse

SITE = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "public")
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8080
TYPES = {".html": "text/html; charset=utf-8", ".xml": "application/xml", ".json": "application/json",
         ".js": "application/javascript", ".css": "text/css", ".txt": "text/plain", ".png": "image/png",
         ".jpg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif", ".svg": "image/svg+xml", ".ico": "image/x-icon",
         ".pf_meta": "application/octet-stream", ".pf_index": "application/octet-stream", ".pf_fragment": "application/octet-stream",
         ".pagefind": "application/octet-stream", ".json": "application/json"}


class H(http.server.BaseHTTPRequestHandler):
    def send_file(self, path, code=200):
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(code)
        self.send_header("Content-Type", TYPES.get(os.path.splitext(path)[1], "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")   # as GitHub Pages does
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        parts = urllib.parse.urlsplit(self.path)
        raw, query = parts.path, ("?" + parts.query if parts.query else "")
        path = urllib.parse.unquote(raw)
        fs = os.path.normpath(os.path.join(SITE, path.lstrip("/")))
        if not fs.startswith(SITE):
            return self.send_error(403)
        # Windows reads "name:x" as an NTFS stream and normpath drops a trailing slash; GitHub
        # Pages (Linux) has neither, so both are treated as missing, as there.
        if ":" in path:
            return self.not_found()
        if os.path.isfile(fs) and not raw.endswith("/"):
            return self.send_file(fs)
        if os.path.isdir(fs):
            if not raw.endswith("/"):
                self.send_response(301)
                self.send_header("Location", raw + "/" + query)
                return self.end_headers()
            idx = os.path.join(fs, "index.html")
            if os.path.isfile(idx):
                return self.send_file(idx)
        if os.path.isfile(fs + ".html"):
            return self.send_file(fs + ".html")
        return self.not_found()

    def not_found(self):
        nf = os.path.join(SITE, "404.html")
        if os.path.isfile(nf):
            return self.send_file(nf, 404)
        self.send_error(404)

    do_HEAD = do_GET

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Serving %s at http://localhost:%d/" % (SITE, PORT))
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
