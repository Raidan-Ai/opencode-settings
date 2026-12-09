#!/usr/bin/env python3
"""Read-only, localhost-only profile status. Does not read credentials/config."""
import argparse
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import html
import json
from pathlib import Path

def serve(target, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/":
                self.send_error(404)
                return
            try:
                marker = json.loads((target / ".raidan-managed.json").read_text(encoding="utf-8"))
                lock = json.loads((target / "sources.lock.json").read_text(encoding="utf-8"))
                counts = Counter(v["source"] for v in lock["skills"].values())
                rows = "".join("<tr><td>"+html.escape(k)+"</td><td>"+html.escape(v["commit"][:12])+"</td><td>"+str(counts[k])+"</td></tr>" for k,v in lock["sources"].items())
                body = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Raidan OpenCode</title><style>body{font:16px system-ui;max-width:850px;margin:48px auto;padding:20px;background:#111827;color:#e5e7eb}table{width:100%;border-collapse:collapse}td,th{padding:12px;text-align:left;border-bottom:1px solid #374151}h1{font-size:28px}code{color:#93c5fd}</style><h1>Raidan OpenCode · Profile status</h1>"""
                body += "<p>Skills: "+str(len(lock["skills"]))+" · Duplicates skipped: "+str(len(lock["duplicates"]))+"</p>"
                body += "<p>Plugins: "+html.escape(", ".join(marker["plugins"]) or "native only")+" · MCP: "+html.escape(", ".join(marker["mcp"]) or "none")+"</p>"
                body += "<table><tr><th>Upstream source</th><th>Commit</th><th>Installed skills</th></tr>"+rows+"</table><p>Static inventory only; runtime health is not implied.</p>"
                data = body.encode("utf-8")
            except (OSError, ValueError, KeyError):
                self.send_error(503, "Managed profile unavailable")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Dashboard: http://127.0.0.1:{port}")
    server.serve_forever()

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--profile", type=Path, default=Path.home()/".config"/"opencode")
    p.add_argument("--port", type=int, default=8877)
    a = p.parse_args()
    serve(a.profile, a.port)
