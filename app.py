"""Quest checklist server. `python app.py` serves the UI, `python app.py update <source>` refreshes a list."""
import json
import os
import sys
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from bottle import Bottle, HTTPResponse, request, response, static_file

import store
import uesp

PORT = int(os.environ.get("PORT", 18492))
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

app = Bottle()


def fail(status: int, message: str) -> HTTPResponse:
    return HTTPResponse(status=status, body=json.dumps({"error": message}), headers={"Content-Type": "application/json"})


def check_source(src: str) -> None:
    if src not in uesp.SOURCES:
        raise fail(404, f"Unknown source {src}")


@app.get("/")
def index():
    return static_file("index.html", root=STATIC)


@app.get("/api/sources")
def sources():
    return {"sources": [{"id": k, "title": v["title"]} for k, v in uesp.SOURCES.items()]}


@app.get("/api/<src>/state")
def get_state(src):
    check_source(src)
    return store.state(src)


@app.post("/api/<src>/progress")
def post_progress(src):
    check_source(src)
    body = request.json or {}
    try:
        return {"changed": store.set_state(src, list(body.get("keys", [])), body.get("state"))}
    except store.StoreError as e:
        raise fail(400, str(e))


@app.post("/api/<src>/acknowledge")
def post_acknowledge(src):
    check_source(src)
    return {"changed": store.acknowledge(src, list((request.json or {}).get("keys", [])))}


@app.post("/api/<src>/restore")
def post_restore(src):
    check_source(src)
    try:
        return {"changed": store.restore(src, (request.json or {}).get("entries"))}
    except store.StoreError as e:
        raise fail(400, str(e))


@app.post("/api/<src>/update")
def post_update(src):
    check_source(src)
    try:
        return {"summary": store.update(src)}
    except store.StoreError as e:
        raise fail(409, str(e))
    except Exception as e:
        raise fail(502, f"UESP download failed: {e}")


@app.get("/api/<src>/export")
def export(src):
    check_source(src)
    _, progress = store.load(src)
    response.set_header("Content-Disposition", f'attachment; filename="{src}_progress_{store.now()[:10]}.json"')
    return progress


@app.post("/api/<src>/import")
def post_import(src):
    check_source(src)
    try:
        return {"imported": store.replace_progress(src, request.json)}
    except store.StoreError as e:
        raise fail(400, str(e))


class ThreadingServer(ThreadingMixIn, WSGIServer):
    daemon_threads = True


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


def main() -> None:
    store.migrate_legacy()
    if len(sys.argv) == 3 and sys.argv[1] == "update":
        print(json.dumps(store.update(sys.argv[2]), indent=1, ensure_ascii=False))
        return
    print(f"[*] Serving on port {PORT}, data in {store.DATA_DIR}", flush=True)
    make_server("0.0.0.0", PORT, app, server_class=ThreadingServer, handler_class=QuietHandler).serve_forever()


if __name__ == "__main__":
    main()
