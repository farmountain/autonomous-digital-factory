"""S13-R3 Phase B slice 1: external witness SERVICE (real HTTP, stdlib only).

A publish-only append-only witness with denyNonFastForwards semantics, exposed over
real localhost HTTP so the client/server separation (and the network trust-domain
boundary) is exercised, not mocked. Synthetic requests only. Cloud deployment binds
the same handler to a third-party host; this is the local operational rehearsal.
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args):  # noqa: A002 - quiet, pytest-safe
        pass

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length) or b"{}")

    def _send(self, code: int, payload: dict):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self._body()
        server: WitnessService = self.server.state  # type: ignore[attr-defined]
        if self.path == "/publish":
            idx = server.publish(body["tag"], body["value"])
            self._send(200, {"index": idx})
        elif self.path == "/rewrite":  # denyNonFastForwards: a rewrite is refused
            try:
                server.rewrite(body["index"])
                self._send(200, {"rewritten": True})
            except PermissionError:
                self._send(403, {"error": "rewrite denied (denyNonFastForwards)"})
        else:
            self._send(404, {"error": "not found"})

    def do_GET(self):
        server: WitnessService = self.server.state  # type: ignore[attr-defined]
        if self.path.startswith("/shortfall"):
            expected = int(self.path.split("=")[1])
            published, short = server.shortfall(expected)
            self._send(200, {"published": published, "shortfall": short})
        elif self.path == "/witnessed":
            self._send(200, {"count": server.count()})
        else:
            self._send(404, {"error": "not found"})


class WitnessService:
    """Standalone append-only witness service with deny-non-fast-forwards."""

    def __init__(self) -> None:
        self._entries: list[dict] = []
        self._lock = threading.Lock()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._httpd.state = self  # type: ignore[attr-defined]

    @property
    def url(self) -> str:
        host = self._httpd.server_address[0]
        port = self._httpd.server_address[1]
        return f"http://{host}:{port}"

    def start(self) -> WitnessService:
        threading.Thread(target=self._httpd.serve_forever, daemon=True).start()
        return self

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()

    def publish(self, tag: str, value: str) -> int:
        with self._lock:
            idx = len(self._entries)
            self._entries.append({"tag": tag, "value": value})
            return idx

    def rewrite(self, index: int) -> None:
        # denyNonFastForwards: rewriting an already-published tip is refused
        raise PermissionError("rewrite is denied (denyNonFastForwards)")

    def count(self) -> int:
        with self._lock:
            return len(self._entries)

    def shortfall(self, expected: int) -> tuple[int, bool]:
        n = self.count()
        return n, n < expected


class WitnessServiceClient:
    """Publish-only client. Never exposes a rewrite/force path."""

    def __init__(self, url: str) -> None:
        self.base = url.rstrip("/")

    def publish(self, tag: str, value: str) -> int:
        req = Request(
            self.base + "/publish",
            data=json.dumps({"tag": tag, "value": value}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req) as r:
            return json.loads(r.read())["index"]

    def _try_rewrite(self, index: int) -> bool:
        try:
            req = Request(
                self.base + "/rewrite",
                data=json.dumps({"index": index}).encode(),
                headers={"Content-Type": "application/json"},
            )
            urlopen(req)
            return True  # should never happen; fail-closed assertion is on the caller
        except HTTPError as e:
            return e.code not in (200,)

    def shortfall(self, expected: int) -> tuple[int, bool]:
        with urlopen(self.base + f"/shortfall?n={expected}") as r:
            d = json.loads(r.read())
        return d["published"], d["shortfall"]
