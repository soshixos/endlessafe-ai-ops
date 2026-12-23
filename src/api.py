#!/usr/bin/env python3
"""API integration layer (stdlib http.server — no pip install).

Demonstrates the job requirement "integrate the AI solution with company
apps and data sources via API": the same search / extract logic in main.py
is exposed as HTTP endpoints so another internal app can call it.

    python3 src/api.py            # listen on http://localhost:8001
    curl localhost:8001/health
    curl -X POST localhost:8001/search -d '{"question": "Berapa lama komplain harus ditanggapi?"}'
    curl -X POST localhost:8001/extract -d '{"text": "INVOICE ... Total: Rp 1.000.000"}'

In production this becomes a FastAPI service behind auth (role header
checked by security.can_access); the endpoint shapes stay the same.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llm import LLMClient, fallback_extract_invoice  # noqa: E402
from search import TfIdfIndex  # noqa: E402
from security import can_access  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
LLM = LLMClient()


def _load_docs():
    docs = []
    for fname in sorted(os.listdir(os.path.join(DATA, "sop"))):
        with open(os.path.join(DATA, "sop", fname), encoding="utf-8") as f:
            docs.append({"source": fname, "text": f.read()})
    return docs


INDEX = TfIdfIndex(_load_docs())


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "llm_mode": LLM.mode})
        else:
            self._send(404, {"error": "unknown endpoint"})

    def do_POST(self):
        role = self.headers.get("X-Role", "staff")
        if self.path == "/search":
            q = self._body().get("question", "")
            retrieved = [d for d in INDEX.search(q)
                         if can_access(role, "internal")]
            self._send(200, LLM.answer_doc(q, retrieved))
        elif self.path == "/extract":
            text = self._body().get("text", "")
            self._send(200, LLM.extract_invoice(text, "api-input.txt")
                       if LLM.mode == "openai" else fallback_extract_invoice(text, "api-input.txt"))
        else:
            self._send(404, {"error": "unknown endpoint"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8001"))
    print(f"Endlessafe AI Ops API on http://localhost:{port} (llm_mode={LLM.mode})")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
