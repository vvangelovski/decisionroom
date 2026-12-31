"""Local, stateless editor. Run python -m decisionroom.studio."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .examples import cases, example
from .matrix import Matrix, Record


def simulate(payload: Record) -> dict[str, object]:
    m = Matrix(payload["draft"])
    report = m.check()
    result: dict[str, object] = {"report": report}
    if report["issues"]:
        return result
    out = m.decide(payload["facts"])
    result["receipt"] = out.evidence
    if "target" in payload:
        target = payload["target"]
        if isinstance(target, list):
            target = tuple(target)
        result["nearest"] = m.nearest(
            payload["facts"], target, locked=payload.get("locked", [])
        )
    domain = m.document["domain"]
    if domain in ("maintenance", "procurement"):
        base = Matrix(example(domain))
        if base.document["fields"] == m.document["fields"]:
            batch = list(cases(domain))
            diff = base.impact(m, batch)
            result.update(changes=len(diff), total=len(batch), examples=diff[:5])
    return result


class Handler(BaseHTTPRequestHandler):
    def send(self, data: object, kind: str = "application/json", code: int = 200) -> None:
        if self.headers.get("Host") != "127.0.0.1:8813":
            self.send_error(403)
            return
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/":
            self.send(Path(__file__).with_name("studio.html").read_bytes(), "text/html")
        elif self.path == "/icon.svg":
            self.send(Path(__file__).with_name("icon.svg").read_bytes(), "image/svg+xml")
        elif self.path in ("/maintenance", "/procurement"):
            domain = self.path[1:]
            self.send({"draft": example(domain), "facts": list(cases(domain))[39]})
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if (
            self.path != "/simulate"
            or self.headers.get("Origin") != "http://127.0.0.1:8813"
            or self.headers.get("Content-Type") != "application/json"
        ):
            self.send_error(403)
            return
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 65536:
                raise ValueError("Use a draft below 64 KiB")
            self.send(simulate(json.loads(self.rfile.read(length))))
        except (
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
            RecursionError,
            OverflowError,
        ) as e:
            self.send({"error": str(e)}, code=400)


def serve() -> None:
    print("Open http://127.0.0.1:8813/")
    HTTPServer(("127.0.0.1", 8813), Handler).serve_forever()


if __name__ == "__main__":
    serve()
