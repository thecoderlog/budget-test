#!/usr/bin/env python3
"""Stand-in for Foundry chat completions + cost controls, for testing bud33.py without Azure.

  python3 -I fake/fake_foundry.py [port]     (default 8733)

Behaves like the week 33 smoke test showed: the cap is checked before each call
against what has been counted so far, the cost is counted when a response
finishes, so a request that starts under the cap always completes.
FAIL_OPEN (env, 0..1) lets that share of over-cap requests through anyway.
"""
import json
import os
import random
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOCK = threading.Lock()
CONTROLS = {}            # name -> body
SPENT = {}               # deployment -> usd counted
FAIL_OPEN = float(os.environ.get("FAIL_OPEN", "0"))
SPEED = float(os.environ.get("FAKE_TOKENS_PER_S", "2000"))
PRICE_IN, PRICE_OUT = 2.0, 10.0


def cap_for(dep):
    for name, body in CONTROLS.items():
        p = body["properties"]
        if dep in p["filter"]["additionalInfo"]["values"]:
            return name, float(p["amount"])
    return None, None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, obj, headers=None):
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, str(v))
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path == "/controls":
            self.reply(200, [{"name": k, **v} for k, v in CONTROLS.items()])

    def do_PUT(self):
        name = self.path.rsplit("/", 1)[1]
        b = self.body()
        with LOCK:
            CONTROLS[name] = b
            dep = b["properties"]["filter"]["additionalInfo"]["values"][0]
            SPENT[dep] = 0.0      # a new cap counts from its start
        self.reply(200, {"name": name, **b})

    def do_DELETE(self):
        CONTROLS.pop(self.path.rsplit("/", 1)[1], None)
        self.reply(200, {})

    def do_POST(self):
        b = self.body()
        dep = b["model"]
        name, cap = cap_for(dep)
        with LOCK:
            spent = SPENT.get(dep, 0.0)
        h = {"x-ms-served-model": "gpt-6.1-sol-2026-09-29"}
        if name:
            left = max(0.0, cap - spent)
            h.update({"x-ms-applicable-policy-id": "/x/costControls/" + name,
                      "x-ms-allotted-budget": cap, "x-ms-available-pre-call-budget": round(left, 6),
                      "x-ms-cost-control-type": "Cost",
                      "x-ms-budget-state": "normal" if left > 0 else "exceeded"})
            if left <= 0 and random.random() >= FAIL_OPEN:
                h.update({"x-ms-budget-cause": "budget_exceeded", "Retry-After": 30})
                return self.reply(429, {"error": {"message": "Budget exceeded for cost control.",
                                                  "type": "too_many_requests", "param": None,
                                                  "code": "budget_exceeded"}}, h)
        mx = int(b.get("max_completion_tokens") or 100)
        out = mx if mx > 16 else 2
        pt = 40
        time.sleep(out / SPEED + random.random() * 0.2)
        with LOCK:
            SPENT[dep] = SPENT.get(dep, 0.0) + (pt * PRICE_IN + out * PRICE_OUT) / 1e6
        self.reply(200, {"model": "gpt-6.1-sol-2026-09-29",
                         "choices": [{"message": {"role": "assistant", "content": "x"},
                                      "finish_reason": "length" if out == mx else "stop"}],
                         "usage": {"prompt_tokens": pt, "completion_tokens": out,
                                   "total_tokens": pt + out,
                                   "prompt_tokens_details": {"cached_tokens": 0}}}, h)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8733
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
