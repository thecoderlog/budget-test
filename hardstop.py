#!/usr/bin/env python3
"""A hard stop in your own code, for when a budget cap on the server isn't enough.

Before each model call it sets aside the most that call can cost, so the calls already
running can never take you past your limit. It also caps how many run at once, and stops
for good on Foundry's budget 429 instead of retrying it. Standard library only.

    stop = HardStop(limit_usd=50, max_in_flight=50, worst_call_usd=0.10)
    status, headers, usd = stop.run(lambda: my_call(prompt))   # raises BudgetStop instead of going over

`my_call` makes one request and returns (HTTP status, headers with lower-case names, dollars it
cost by your own count: usage x price). Set max_tokens on every call, so worst_call_usd is real.

Try it against the fake server: python3 fake/fake_foundry.py &  then  python3 hardstop.py
"""
import threading


class BudgetStop(Exception):
    pass


class HardStop:
    def __init__(self, limit_usd, max_in_flight, worst_call_usd):
        self.limit, self.worst = limit_usd, worst_call_usd
        self.slots = threading.BoundedSemaphore(max_in_flight)
        self.lock, self.spent, self.held, self.stopped = threading.Lock(), 0.0, 0.0, False

    def run(self, call):
        with self.slots:
            with self.lock:
                if self.stopped or self.spent + self.held + self.worst > self.limit:
                    self.stopped = True
                    raise BudgetStop("stopped at $%.4f of $%.2f" % (self.spent, self.limit))
                self.held += self.worst
            try:
                status, headers, usd = call()
            finally:
                with self.lock:
                    self.held -= self.worst
            with self.lock:
                self.spent += usd
                if status == 429 and headers.get("x-ms-budget-cause") == "budget_exceeded":
                    self.stopped = True     # the cap on the server tripped: stop, don't retry
            return status, headers, usd


if __name__ == "__main__":
    # Demo against fake/fake_foundry.py (no Azure, no money): a $1 limit, 48 at once, 4,000-token answers.
    import json
    import os
    import urllib.request

    url = os.environ.get("BT_FAKE", "http://127.0.0.1:8733") + "/openai/v1/chat/completions"

    def call():
        body = {"model": "demo", "messages": [{"role": "user", "content": "hi"}], "max_completion_tokens": 4000}
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            u = json.loads(r.read())["usage"]
            return r.status, {k.lower(): v for k, v in r.headers.items()}, \
                (u["prompt_tokens"] * 2 + u["completion_tokens"] * 10) / 1e6   # gpt-6.1-sol list price

    stop = HardStop(limit_usd=1.00, max_in_flight=48, worst_call_usd=0.041)

    def worker():
        while True:
            try:
                stop.run(call)
            except BudgetStop:
                return

    threads = [threading.Thread(target=worker) for _ in range(48)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print("limit $1.00, spent $%.4f (never over)" % stop.spent)
