"""Run: python app.py. A local-only web server (standard library)."""
import argparse
import json
import secrets
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
from agent import packet
from intake import pdf_preview, discover, alerts, parse_resume
from store import Store

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(32)
MAX_BODY = 2 * 1024 * 1024

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Avoid unnecessarily logging pasted résumé data.
        return

    def send_bytes(self, data, mime, status=200, attachment=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        if attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{attachment}"')
        self.end_headers()
        self.wfile.write(data)

    def json(self, value, status=200):
        self.send_bytes(json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def host_ok(self):
        return self.headers.get("Host") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

    def do_GET(self):
        if not self.host_ok():
            return self.json({"error": "Invalid host."}, 403)
        path = urlsplit(self.path).path
        db = self.server.store
        try:
            if path == "/":
                return self.send_bytes((ROOT/"static/index.html").read_text(encoding="utf-8").replace("__SERVER_TOKEN__", TOKEN).encode(), "text/html; charset=utf-8")
            if path in ("/style.css", "/main.js", "/workspace.js"):
                return self.send_bytes((ROOT/"static"/path[1:]).read_bytes(), "text/css; charset=utf-8" if path.endswith(".css") else "text/javascript; charset=utf-8")
            if self.headers.get("X-ApplyPilot-Token") != TOKEN:
                return self.json({"error": "Unauthorized request."}, 403)
            if path == "/api/state":
                return self.json({"profile": db.profile(), "jobs": db.jobs()})
            if path == "/api/export":
                return self.send_bytes(db.export().encode("utf-8-sig"), "text/csv; charset=utf-8", attachment="application-tracker.csv")
            if path == "/api/template":
                return self.send_bytes(b"title,company,source,location,type,url,description\n", "text/csv; charset=utf-8", attachment="job-import-template.csv")
            if path.startswith("/api/jobs/"):
                parts = path.strip("/").split("/")
                jid = int(parts[2])
                j = db.get(jid)
                if len(parts) == 3:
                    return self.json(j)
                if len(parts) == 4 and parts[3] == "packet":
                    return self.send_bytes(packet(db.profile(), j, j["match"]).encode(), "text/plain; charset=utf-8", attachment=f"application-{jid}.txt")
            return self.json({"error": "Not found."}, 404)
        except (ValueError, IndexError) as ex:
            return self.json({"error": str(ex)}, 400)
        except Exception:
            return self.json({"error": "Unexpected local server error."}, 500)

    def do_POST(self):
        if not self.host_ok() or self.headers.get("Origin") not in (None, f"http://127.0.0.1:{self.server.server_port}", f"http://localhost:{self.server.server_port}") or self.headers.get("X-ApplyPilot-Token") != TOKEN:
            return self.json({"error": "Unauthorized request."}, 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            path = urlsplit(self.path).path
            if path == "/api/pdf":
                if not 0 < size <= 5*1024*1024:
                    return self.json({"error":"Select a PDF up to 5 MB."},413)
                return self.json(pdf_preview(self.rfile.read(size)))
            if size < 0 or size > MAX_BODY:
                return self.json({"error": "Request too large (2 MB maximum)."}, 413)
            data = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("Request must be an object.")
            db = self.server.store
            if path == "/api/discover":
                return self.json(discover(data))
            if path == "/api/alerts":
                return self.json({"jobs":alerts(str(data.get("text",""))[:80000])})
            if path == "/api/parse":
                return self.json(parse_resume(str(data.get("text",""))[:26000]))
            if path == "/api/profile":
                return self.json(db.save_profile(data))
            if path == "/api/jobs":
                return self.json({"id": db.add(data)})
            if path == "/api/import":
                return self.json(db.import_csv(str(data.get("csv", ""))))
            if path == "/api/demo":
                return self.json(db.demo())
            if path == "/api/clear-demo":
                return self.json(db.clear_demo())
            if path == "/api/run":
                return self.json(db.run())
            if path.startswith("/api/jobs/"):
                parts = path.strip("/").split("/")
                if len(parts) == 4:
                    jid = int(parts[2])
                    if parts[3] == "prepare":
                        return self.json(db.prepare(jid,data.get("style","standard")))
                    if parts[3] == "status":
                        return self.json(db.set_status(jid, data.get("status"), data.get("confirmed", False)))
                    if parts[3] == "edit":
                        return self.json(db.edit(jid, data))
            return self.json({"error": "Not found."}, 404)
        except (ValueError, TypeError, IndexError) as ex:
            return self.json({"error": str(ex)}, 400)
        except Exception:
            return self.json({"error": "Unexpected local server error."}, 500)

def serve(port=8766, database=ROOT/"data/applypilot.sqlite3", open_browser=True):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.store = Store(database)
    url = f"http://127.0.0.1:{server.server_port}"
    print("ApplyPilot running:", url, "\nPress Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--database", type=Path, default=ROOT/"data/applypilot.sqlite3")
    parser.add_argument("--no-browser", action="store_true")
    opts = parser.parse_args()
    serve(opts.port, opts.database, not opts.no_browser)
