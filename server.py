import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import parse_qs, urlsplit

from models import Models
from retrieval import MANUALS, ask, open_store
from store import Conflict

ROOT = Path(__file__).resolve().parent
HOST, PORT = "127.0.0.1", 3013
PAGES = {"index.html": "text/html; charset=utf-8", "app.js": "text/javascript",
         "style.css": "text/css", "mark.svg": "image/svg+xml", "geist.woff2": "font/woff2"}
SLOTS = BoundedSemaphore(4)


def require(data, *names):
    if not isinstance(data, dict) or set(data) != set(names):
        raise ValueError("Check the request fields.")


def plan(models, data):
    require(data, "done", "rejected", "failed", "queued")
    if any(type(n) is not int or not 0 <= n < 2**53 for n in data.values()):
        raise ValueError("Expected nonnegative counters.")
    choice = models.generate(
        "Select the next diagnostic tool for these server counters. If there are failures, "
        "choose errors. If there are rejected requests, choose admission. Otherwise choose health. "
        "Reply with one word only: errors, admission or health.", json.dumps(data), 6)
    return {"tool": choice.lower().strip(" .\n"), "model": models.names["generate"]}


def runbook(store, models, data):
    require(data, "tool")
    queries = {"admission": "What status code does excess load return?",
               "errors": "What does the service return on model failure or timeout?",
               "health": "What does the health endpoint return?"}
    if data["tool"] not in tuple(queries):
        raise ValueError("Unknown diagnostic tool.")
    result = ask(store, models, "reader", queries[data["tool"]], source="relay")
    if result["abstained"]:
        return {"guidance": None}
    hit = result["hits"][0]
    with store.lock:
        source = next((d for d in store.library("reader") if d["key"] == "relay"), None)
        if (not source or source["version"] != hit["version"] or source["version"] != 1
                or source["text"] != (MANUALS/"relay.md").read_text()):
            return {"guidance": None}
        return {"guidance": dict(answer=result["answer"], title=hit["title"], version=hit["version"],
                                 section=hit["section"], mode=result["mode"])}


class Handler(BaseHTTPRequestHandler):
    timeout = 15

    def log_message(self, *args):
        pass

    def reply(self, status, body, mime="application/json"):
        content = body if isinstance(body, bytes) else json.dumps(body, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def dispatch(self):
        address = f"{HOST}:{PORT}"
        site = self.headers.get("Sec-Fetch-Site", "none")
        launch = (self.command == "GET" and self.path == "/" and site == "same-site"
                  and self.headers.get("Sec-Fetch-Mode") == "navigate"
                  and self.headers.get("Sec-Fetch-Dest") == "document"
                  and self.headers.get("Sec-Fetch-User") == "?1"
                  and self.headers.get("Referer") == "http://127.0.0.1:3034/")
        if (self.headers.get("Host") != address
                or self.headers.get("Origin", "http://" + address) != "http://" + address
                or (site not in ("none", "same-origin") and not launch)):
            return self.reply(403, {"error": "Use the local Strata address."})
        url = urlsplit(self.path)
        store, models = self.server.store, self.server.models
        if self.command == "GET":
            page = url.path[1:] or "index.html"
            if page in PAGES:
                return self.reply(200, (ROOT/"web"/page).read_bytes(), PAGES[page])
            if url.path == "/api/library":
                role = parse_qs(url.query).get("role", ["reader"])[0]
                return self.reply(200, dict(documents=store.library(role), models=models.names))
        elif url.path in ("/api/ask", "/api/document", "/api/delete", "/api/plan", "/api/runbook"):
            if self.headers.get_content_type() != "application/json":
                return self.reply(415, {"error": "Use JSON."})
            size = self.headers.get("Content-Length", "")
            if not re.fullmatch("[0-9]{1,9}", size) or self.headers.get("Transfer-Encoding"):
                raise ValueError("Content length required.")
            if int(size) > 320000:
                return self.reply(413, {"error": "Request too large."})
            raw = self.rfile.read(int(size))
            try:
                if len(raw) != int(size):
                    raise ValueError
                data = json.loads(raw.decode())
                json.dumps(data, ensure_ascii=False).encode()
            except (ValueError, RecursionError):
                raise ValueError("Send a complete UTF-8 JSON object.") from None
            if not SLOTS.acquire(blocking=False):
                return self.reply(429, {"error": "The local model is busy. Try again shortly."})
            try:
                if url.path == "/api/ask":
                    require(data, "role", "question")
                    result = ask(store, models, **data)
                elif url.path == "/api/document":
                    require(data, "key", "expected", "title", "text", "access")
                    result = store.put(**data)
                elif url.path == "/api/delete":
                    require(data, "key", "expected")
                    store.delete(**data)
                    result = {"deleted": True}
                elif url.path == "/api/plan":
                    result = plan(models, data)
                else:
                    result = runbook(store, models, data)
                return self.reply(200, result)
            finally:
                SLOTS.release()
        self.reply(404, {"error": "Unknown endpoint."})

    def do_GET(self):
        try:
            self.dispatch()
        except Conflict as error:
            self.reply(409, {"error": str(error)})
        except ValueError as error:
            self.reply(400, {"error": str(error)})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except (OSError, RuntimeError):
            self.reply(503, {"error": "Local model or storage unavailable. Refresh before retrying."})

    do_POST = do_GET


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, PORT), Handler) as server:
        server.models = Models()
        server.store = open_store(ROOT/"data"/"library.json", server.models)
        print(f"Strata at http://{HOST}:{PORT}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
