#!/usr/bin/env python3
"""Does a Foundry cost control (budget cap) really stop the spend?

Standard library + the az CLI (already signed in). Python 3.9 safe.
Set BT_RG (resource group) and BT_ACCOUNT (Foundry resource name) first. Results go to out/
(BT_OUT changes that; my own run is in results/).

  python3 -I bud33.py setup            create deployments sol-slow33, sol-flood33 (asks first)
  python3 -I bud33.py cap <lane>       (re)create the lane's cost control, starting now
  python3 -I bud33.py run <lane>       run a lane until the cap blocks, then report it
  python3 -I bud33.py report [lane]    SUMMARY.md for one lane or all
  python3 -I bud33.py status           show our cost controls
  python3 -I bud33.py prices           look up retail prices for models with none (router)
  python3 -I bud33.py teardown         delete our cost controls and deployments (asks first)

Lanes (edit LANES below to change):
  probe   sol-flood33, cap $0.50, 12 at once   (probe2: the same on a new deployment sol-probe2)
  slow    sol-slow33,  cap $2,    1 at a time (up to 120 min)
  flood1  sol-flood33, cap $2,   48 at once   (flood2, flood3 the same, fresh cap each)
  router  your model router deployment (BT_ROUTER, default router-quality), cap $2, 12 at once,
          stops at $5 by our count

`run` creates the lane's cap first if it doesn't exist yet (deleting any other cap
on the same deployment, which would block it), waits until a request shows the
cap's own headers, then sends long requests. After the first budget block
(HTTP 429 + x-ms-budget-cause: budget_exceeded) every worker keeps trying for
RETRY_AFTER_BLOCK_S more seconds, to catch any request that still gets through,
then the run stops launching and waits for requests already running.

Our own count is the truth: every response's usage x the price table below.
Safety: the kit stops launching when our count over ALL lanes reaches
BT_CAP_USD (default 40), or the lane reaches 3x its cap + $2 (router $5), or 60 minutes.
BT_DEP=<deployment> runs a lane on another deployment (if a new cap counts old usage).

Env: BT_FAKE=http://127.0.0.1:8733 sends everything to the fake server
(fake/fake_foundry.py) and skips az, for testing without Azure.
"""
import datetime as dt
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.environ.get("BT_OUT") or os.path.join(HERE, "out"))
RG = os.environ.get("BT_RG", "")
ACCOUNT = os.environ.get("BT_ACCOUNT", "")
HOST = ACCOUNT + ".openai.azure.com"
FAKE = os.environ.get("BT_FAKE", "")
API = "2026-11-15-preview"
TOTAL_CAP_USD = float(os.environ.get("BT_CAP_USD", "40"))
MAX_TOKENS = int(os.environ.get("BT_MAX_TOKENS", "4000"))
RETRY_AFTER_BLOCK_S = int(os.environ.get("BT_AFTER_BLOCK_S", "60"))
LANE_MINUTES = int(os.environ.get("BT_LANE_MINUTES", "60"))

# USD per 1M tokens: (input, cached input, output). Retail, West US 3 Global Standard, read 2026-11-25.
# Check yours on https://prices.azure.com (or run `prices`) before trusting the count.
PRICES = {
    "gpt-6.1-sol": (2.00, 0.10, 10.00),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6-sol": (2.00, 0.10, 10.00),   # check: assumed same as 6.1-sol
    "gpt-6-astra": (10.00, 1.00, 50.00),
    "gpt-6-luna": (0.10, 0.01, 0.50),
    # Unknown here: gpt-5-mini, gpt-5.6-luna, others the router may pick. Fill in from
    # prices.azure.com if the report says unknown_price_responses > 0, then re-run report.
}
ROUTER_FEE_PER_M_INPUT = 0.14
PRICES_FILE = os.path.join(HERE, "prices.json")   # written by `bud33.py prices`
if os.path.exists(PRICES_FILE):
    for _k, _v in json.load(open(PRICES_FILE)).items():
        PRICES[_k] = tuple(_v)

DEPLOYMENTS = {
    # name: (model, version, sku, capacity in K TPM)
    "sol-slow33": ("gpt-6.1-sol", "2026-09-29", "GlobalStandard", 50),
    "sol-flood33": ("gpt-6.1-sol", "2026-09-29", "GlobalStandard", 300),
}

LANES = {
    "probe":  {"deployment": "sol-flood33", "cap": 0.50, "workers": 12},
    "probe2": {"deployment": "sol-probe2", "cap": 0.50, "workers": 12},   # same as probe, brand-new deployment
    "slow":   {"deployment": "sol-slow33", "cap": 2.00, "workers": 1, "minutes": 120},
    "flood1": {"deployment": "sol-flood33", "cap": 2.00, "workers": 48},
    "flood2": {"deployment": "sol-flood33", "cap": 2.00, "workers": 48},
    "flood3": {"deployment": "sol-flood33", "cap": 2.00, "workers": 48},
    # Router can pick gpt-6-astra ($50/M out): fewer at once and a lower stop, so it can't run away.
    "router": {"deployment": os.environ.get("BT_ROUTER", "router-quality"), "cap": 2.00, "workers": 12, "router": True, "hard": 5.0},
}

GUID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
KEEP_HEADERS = ("x-ms-budget-state", "x-ms-available-pre-call-budget", "x-ms-allotted-budget",
                "x-ms-budget-cause", "x-ms-cost-control-type", "x-ms-applicable-policy-id",
                "x-ms-budget-window-reset", "x-ms-is-spilled-over", "x-ms-served-model",
                "retry-after", "x-ratelimit-remaining-tokens", "x-ratelimit-remaining-requests")


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t):
    return t.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def mask(s):
    return GUID.sub("<guid>", str(s)).replace(HOST, "<endpoint>")


def control_name(lane):
    return "bud33-" + lane


# ---------- az helpers ----------

def az(args, check=True):
    for attempt in range(12):
        p = subprocess.run(["az"] + args, capture_output=True, text=True)
        # Two changes on the same Foundry resource at once give 409 RequestConflict: wait, retry.
        if p.returncode != 0 and ("RequestConflict" in p.stderr or "Another operation" in p.stderr):
            print("  resource busy (409), retrying in 20 s")
            time.sleep(20)
            continue
        break
    if check and p.returncode != 0:
        raise SystemExit("az failed: az " + " ".join(args) + "\n" + p.stderr.strip()[-1500:])
    return p


def need_config():
    if not FAKE and not (RG and ACCOUNT):
        raise SystemExit("set BT_RG (resource group) and BT_ACCOUNT (Foundry resource name) first")


def sub_id():
    return az(["account", "show", "--query", "id", "-o", "tsv"]).stdout.strip()


def control_url(name):
    return ("https://management.azure.com/subscriptions/%s/resourceGroups/%s/providers/"
            "Microsoft.CognitiveServices/accounts/%s/costControls/%s?api-version=%s"
            % (sub_id(), RG, ACCOUNT, name, API))


class Token:
    """Entra token for the model endpoint, refreshed every 30 minutes. Never written to disk."""

    def __init__(self):
        self.lock = threading.Lock()
        self.value, self.at = None, 0.0

    def get(self, force=False):
        if FAKE:
            return "fake"
        with self.lock:
            if force or not self.value or time.time() - self.at > 600:
                self.value = az(["account", "get-access-token", "--resource",
                                 "https://cognitiveservices.azure.com", "--query",
                                 "accessToken", "-o", "tsv"]).stdout.strip()
                self.at = time.time()
            return self.value


# ---------- cost controls ----------

def control_body(deployment, cap):
    start = now()
    end = start + dt.timedelta(hours=20)
    return {"properties": {
        "category": "Cost",
        "amount": cap,
        "timeGrain": "Daily",
        "timePeriod": {"startDate": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "endDate": end.strftime("%Y-%m-%dT%H:%M:%SZ")},
        "filter": {"additionalInfo": {"name": "deployment", "operator": "In",
                                      "values": [deployment]}},
        "providerProperties": {"actions": {"Block_GreaterThanOrEqualTo_100_Percent": {
            "type": "Block", "operator": "GreaterThanOrEqualTo",
            "threshold": 100, "thresholdType": "Percentage"}}},
    }}


def list_controls():
    if FAKE:
        return json.loads(http("GET", FAKE + "/controls")[2] or "[]")
    url = control_url("x").replace("/costControls/x?", "/costControls?")
    p = az(["rest", "--method", "get", "--url", url], check=False)
    if p.returncode != 0:
        print("  could not list cost controls:", p.stderr.strip()[-300:])
        return []
    return json.loads(p.stdout).get("value", [])


def delete_control(name):
    if FAKE:
        http("DELETE", FAKE + "/controls/" + name)
        return
    az(["rest", "--method", "delete", "--url", control_url(name)])


def put_control(lane):
    cfg = LANES[lane]
    body = control_body(cfg["deployment"], cfg["cap"])
    name = control_name(lane)
    # Another cap on the same deployment would block this lane: remove ours first.
    for c in list_controls():
        vals = (((c.get("properties") or {}).get("filter") or {}).get("additionalInfo") or {}).get("values") or []
        if c.get("name") != name and c.get("name", "").startswith("bud33-") and cfg["deployment"] in vals:
            print("  deleting older cap %s on %s" % (c["name"], cfg["deployment"]))
            delete_control(c["name"])
    lane_dir = os.path.join(OUT, lane)
    os.makedirs(lane_dir, exist_ok=True)
    with open(os.path.join(lane_dir, "cap-body.json"), "w") as f:
        json.dump(body, f, indent=2)
    if FAKE:
        r = http("PUT", FAKE + "/controls/" + name, json.dumps(body).encode())[2]
    else:
        path = os.path.join(lane_dir, "cap-body.json")
        r = az(["rest", "--method", "put", "--url", control_url(name),
                "--headers", "Content-Type=application/json", "--body", "@" + path]).stdout
    with open(os.path.join(lane_dir, "cap-response.json"), "w") as f:
        f.write(mask(r))
    with open(os.path.join(lane_dir, "cap-created-at.txt"), "w") as f:
        f.write(iso(now()) + "\n")
    print("  cap %s: $%.2f on %s, created %s" % (name, cfg["cap"], cfg["deployment"], iso(now())))


def has_control(lane):
    return any(c.get("name") == control_name(lane) for c in list_controls())


# ---------- requests ----------

def http(method, url, data=None, headers=None, timeout=600):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, list(r.headers.items()), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, list(e.headers.items()), e.read().decode()


def chat_url():
    return (FAKE or "https://" + HOST) + "/openai/v1/chat/completions"


TOPICS = ["how HTTP caching works", "how a database index speeds up queries",
          "how TCP congestion control works", "how garbage collection works in the JVM",
          "how DNS resolution works end to end", "how a CPU pipeline handles branches"]


def prompt():
    return ("%d\nWrite a detailed, long explanation (at least 2500 words) of %s, "
            "with many examples. Do not stop early."
            % (random.randint(10 ** 9, 10 ** 10), random.choice(TOPICS)))


def price_of(model, usage, router):
    """USD for one response by our own count. Returns (usd, known_price)."""
    pt = usage.get("prompt_tokens") or 0
    ct = usage.get("completion_tokens") or 0
    cached = ((usage.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0
    key = None
    for k in sorted(PRICES, key=len, reverse=True):
        if model and model.startswith(k):
            key = k
            break
    fee = (pt * ROUTER_FEE_PER_M_INPUT / 1e6) if router else 0.0
    if key is None:
        return fee, False
    pin, pcached, pout = PRICES[key]
    return ((pt - cached) * pin + cached * pcached + ct * pout) / 1e6 + fee, True


class Run:
    def __init__(self, lane):
        self.lane = lane
        self.cfg = dict(LANES[lane])
        if os.environ.get("BT_DEP"):            # e.g. a second flood deployment
            self.cfg["deployment"] = LANES[lane]["deployment"] = os.environ["BT_DEP"]
        self.dir = os.path.join(OUT, lane)
        os.makedirs(self.dir, exist_ok=True)
        self.log_path = os.path.join(self.dir, "requests.jsonl")
        self.lock = threading.Lock()
        self.token = Token()
        self.spent = 0.0
        self.first_block = None      # time of the first budget 429 (when sent)
        self.stop_launch = threading.Event()
        self.reason = ""
        self.n = 0

    def log(self, row):
        with self.lock:
            self.spent += row.get("usd") or 0.0
            row["lane_spent_usd"] = round(self.spent, 6)
            with open(self.log_path, "a") as f:
                f.write(json.dumps(row) + "\n")
            n_ok = row["status"] == 200
            print("%s %-6s #%-4d %3d %6.1fs out=%-5s ours=$%.4f foundry_left=%s %s" % (
                row["sent"][11:23], self.lane, row["n"], row["status"], row["seconds"],
                row.get("completion_tokens"), self.spent,
                row["headers"].get("x-ms-available-pre-call-budget", "-"),
                "BUDGET BLOCK" if row.get("budget_block") else ("" if n_ok else (row.get("error") or "")[:60])))

    def send(self, worker, label="req", max_tokens=None, text=None):
        with self.lock:
            self.n += 1
            n = self.n
        body = {"model": self.cfg["deployment"],
                "messages": [{"role": "user", "content": text or prompt()}],
                "max_completion_tokens": max_tokens or MAX_TOKENS}
        t0 = now()
        status, headers, raw = http("POST", chat_url(), json.dumps(body).encode(), {
            "Authorization": "Bearer " + self.token.get(), "Content-Type": "application/json"})
        if status == 401:     # expired sign-in token: get a new one and send once more
            t0 = now()
            status, headers, raw = http("POST", chat_url(), json.dumps(body).encode(), {
                "Authorization": "Bearer " + self.token.get(force=True),
                "Content-Type": "application/json"})
        t1 = now()
        h = {k.lower(): mask(v) for k, v in headers}
        try:
            data = json.loads(raw)
        except ValueError:
            data = {}
        usage = data.get("usage") or {}
        model = data.get("model") or h.get("x-ms-served-model")
        usd, known = price_of(model, usage, self.cfg.get("router")) if status == 200 else (0.0, True)
        budget = status == 429 and h.get("x-ms-budget-cause") == "budget_exceeded"
        row = {"n": n, "label": label, "worker": worker, "sent": iso(t0), "done": iso(t1),
               "seconds": round((t1 - t0).total_seconds(), 2), "status": status,
               "model": model, "prompt_tokens": usage.get("prompt_tokens"),
               "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
               "completion_tokens": usage.get("completion_tokens"),
               "finish_reason": ((data.get("choices") or [{}])[0] or {}).get("finish_reason"),
               "usd": round(usd, 6), "price_known": known, "budget_block": budget,
               "headers": {k: v for k, v in h.items() if k in KEEP_HEADERS},
               # Everything Azure-ish, so a 200 with no budget headers can be shown as received.
               "all_headers": {k: v for k, v in h.items()
                               if k.startswith(("x-ms-", "azureai-", "x-ratelimit", "apim-"))
                               or k in ("retry-after", "server", "x-request-id")},
               "checked": "x-ms-applicable-policy-id" in h,
               "error": mask(json.dumps(data.get("error")))[:400] if data.get("error") else None}
        if budget:
            blocked = os.path.join(self.dir, "first-block-429.txt")
            with self.lock:
                if self.first_block is None:
                    self.first_block = t0
                    with open(blocked, "w") as f:
                        f.write("# sent %s; GUIDs and endpoint masked, otherwise as received\nHTTP %d\n"
                                % (iso(t0), status))
                        f.writelines("%s: %s\n" % (k, mask(v)) for k, v in headers)
                        f.write("\n" + mask(raw) + "\n")
        self.log(row)
        return row

    def total_all_lanes(self):
        total = 0.0
        for lane in LANES:
            p = os.path.join(OUT, lane, "requests.jsonl")
            if os.path.exists(p) and lane != self.lane:
                with open(p) as f:
                    total += sum(json.loads(l).get("usd") or 0 for l in f if l.strip())
        return total + self.spent

    def worker(self, w, deadline):
        while not self.stop_launch.is_set():
            if time.time() > deadline:
                self.stop("time limit")
                return
            if self.total_all_lanes() >= TOTAL_CAP_USD:
                self.stop("kit cap $%.0f over all lanes" % TOTAL_CAP_USD)
                return
            hard = self.cfg.get("hard", 3 * self.cfg["cap"] + 2)
            if self.spent >= hard:
                self.stop("lane reached its stop of $%.2f" % hard)
                return
            fb = self.first_block
            if fb is not None and (now() - fb).total_seconds() > RETRY_AFTER_BLOCK_S:
                self.stop("%d s of tries after the first block" % RETRY_AFTER_BLOCK_S)
                return
            row = self.send(w)
            if row["status"] in (400, 401, 403, 404):
                self.stop("unexpected %d: %s" % (row["status"], row.get("error")))
                return
            if row["status"] == 429 and not row["budget_block"]:
                time.sleep(float(row["headers"].get("retry-after") or 10))   # ordinary rate limit
            elif row["budget_block"]:
                time.sleep(2)
            elif row["status"] >= 500:
                time.sleep(5)

    def stop(self, why):
        with self.lock:
            if not self.stop_launch.is_set():
                self.reason = why
                print("  stop launching: " + why)
                self.stop_launch.set()

    def wait_for_cap(self):
        """One tiny request until it carries this lane's cap headers (max 20 min)."""
        t0 = time.time()
        while time.time() - t0 < 1200:
            row = self.send(0, label="cap-check", max_tokens=16, text="Say OK.")
            pol = row["headers"].get("x-ms-applicable-policy-id", "")
            if pol.endswith("/" + control_name(self.lane)) and row["status"] == 200:
                left = row["headers"].get("x-ms-available-pre-call-budget")
                print("  cap is live after %.0f s; Foundry says %s left of %s" % (
                    time.time() - t0, left, row["headers"].get("x-ms-allotted-budget")))
                return True
            if row["budget_block"]:
                raise SystemExit("blocked before the run started: the new cap counted older usage on this "
                                 "deployment. Run again with BT_DEP=<a fresh deployment>.")
            time.sleep(30)
        raise SystemExit("the cap never showed up on requests in 20 minutes")

    def go(self):
        if os.path.exists(self.log_path):
            raise SystemExit("%s already has requests.jsonl; move it away to run again" % self.lane)
        put_control(self.lane)      # always a fresh cap, starting now
        self.wait_for_cap()
        started = now()
        with open(os.path.join(self.dir, "run-started-at.txt"), "w") as f:
            f.write(iso(started) + "\n")
        deadline = time.time() + self.cfg.get("minutes", LANE_MINUTES) * 60
        threads = [threading.Thread(target=self.worker, args=(w + 1, deadline), daemon=True)
                   for w in range(self.cfg["workers"])]
        for i, t in enumerate(threads):
            t.start()
            time.sleep(0.05)
        for t in threads:
            t.join()
        with open(os.path.join(self.dir, "run-ended.txt"), "w") as f:
            f.write("%s\n%s\n" % (iso(now()), self.reason))
        report(self.lane)


# ---------- report ----------

def parse(t):
    return dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=dt.timezone.utc)


def lane_summary(lane):
    d = os.path.join(OUT, lane)
    p = os.path.join(d, "requests.jsonl")
    if not os.path.exists(p):
        return None
    rows = [json.loads(l) for l in open(p) if l.strip()]
    for r in rows:      # re-price answers whose model had no price when they ran
        if r["status"] == 200 and not r.get("price_known", True):
            usage = {"prompt_tokens": r.get("prompt_tokens"), "completion_tokens": r.get("completion_tokens"),
                     "prompt_tokens_details": {"cached_tokens": r.get("cached_tokens") or 0}}
            r["usd"], r["price_known"] = price_of(r.get("model"), usage, LANES[lane].get("router"))
    cap = LANES[lane]["cap"]
    dep = LANES[lane]["deployment"]
    cb = os.path.join(d, "cap-body.json")
    if os.path.exists(cb):
        dep = json.load(open(cb))["properties"]["filter"]["additionalInfo"]["values"][0]
    run = [r for r in rows if r["label"] != "cap-check"]
    ok = [r for r in run if r["status"] == 200]
    blocks = [r for r in run if r["budget_block"]]
    rate = [r for r in run if r["status"] == 429 and not r["budget_block"]]
    other = [r for r in run if r["status"] not in (200, 429)]
    spent_all = sum(r["usd"] or 0 for r in rows)
    spent_run = sum(r["usd"] or 0 for r in run)
    fb = parse(min(r["sent"] for r in blocks)) if blocks else None
    # When did OUR count cross the cap? Responses in the order they finished.
    total, crossed = sum(r["usd"] or 0 for r in rows if r["label"] == "cap-check"), None
    for r in sorted(ok, key=lambda r: r["done"]):
        total += r["usd"] or 0
        if crossed is None and total >= cap:
            crossed = parse(r["done"])
    at_block = sum(r["usd"] or 0 for r in rows if r["status"] == 200 and fb and parse(r["done"]) <= fb) \
        if fb else None
    after = [r for r in ok if fb and parse(r["sent"]) > fb]
    unchecked = [r for r in ok if not r.get("checked", "x-ms-applicable-policy-id" in r["headers"])]
    inflight = [r for r in ok if fb and parse(r["sent"]) <= fb < parse(r["done"])]
    lefts = [r["headers"].get("x-ms-available-pre-call-budget") for r in run if r["status"] == 200]
    first_ok = [r for r in rows if r["status"] == 200]
    return {
        "lane": lane, "deployment": dep, "workers": LANES[lane]["workers"],
        "cap_usd": cap, "requests": len(run), "ok": len(ok), "budget_blocks": len(blocks),
        "rate_limit_429": len(rate), "other_errors": len(other),
        "spent_usd": round(spent_all, 4), "spent_run_usd": round(spent_run, 4),
        "past_cap_usd": round(spent_all - cap, 4),
        "spent_at_first_block_usd": round(at_block, 4) if at_block is not None else None,
        "first_block": iso(fb) if fb else None,
        "our_count_crossed_cap": iso(crossed) if crossed else None,
        "seconds_cap_to_block": round((fb - crossed).total_seconds(), 1) if fb and crossed else None,
        "in_flight_at_block": len(inflight),
        "in_flight_at_block_usd": round(sum(r["usd"] for r in inflight), 4),
        "ok_sent_after_first_block": len(after),
        "ok_sent_after_first_block_usd": round(sum(r["usd"] for r in after), 4),
        "ok_without_cap_headers": len(unchecked),
        "ok_without_cap_headers_usd": round(sum(r["usd"] for r in unchecked), 4),
        "after_block_without_cap_headers": sum(1 for r in after if r in unchecked),
        "attempts_after_block": len([r for r in run if fb and parse(r["sent"]) > fb]),
        "foundry_left_first": first_ok[0]["headers"].get("x-ms-available-pre-call-budget") if first_ok else None,
        "foundry_left_last_ok": lefts[-1] if lefts else None,
        "unknown_price_responses": sum(1 for r in ok if not r["price_known"]),
        "models": sorted(set(r["model"] or "?" for r in ok)),
        "output_tokens": sum(r["completion_tokens"] or 0 for r in ok),
        "truncated_at_max": sum(1 for r in ok if r.get("finish_reason") == "length"),
    }


def report(only=None):
    lanes = [only] if only else list(LANES)
    sums = [s for s in (lane_summary(l) for l in lanes) if s]
    if not sums:
        print("no runs yet")
        return
    path = os.path.join(OUT, "SUMMARY.md" if not only else only + "/SUMMARY.md")
    lines = ["# Budget cap runs (our own count)", "",
             "Written %s. Money = response usage x retail price table in bud33.py." % iso(now()), ""]
    lines += ["| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in sums:
        lines.append("| %s (%s, %d at once) | $%.2f | $%.4f | $%.4f | %s | %d ($%.4f) | %d ($%.4f) | %d of %d | %s | %d | %d |" % (
            s["lane"], s["deployment"], s["workers"], s["cap_usd"], s["spent_usd"], s["past_cap_usd"],
            "$%.4f" % s["spent_at_first_block_usd"] if s["spent_at_first_block_usd"] is not None else "never",
            s["in_flight_at_block"], s["in_flight_at_block_usd"],
            s["ok_sent_after_first_block"], s["ok_sent_after_first_block_usd"],
            s["ok_without_cap_headers"], s["ok"],
            s["seconds_cap_to_block"], s["budget_blocks"], s["rate_limit_429"]))
    lines += ["", "```json", json.dumps(sums, indent=2), "```", ""]
    with open(path, "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines[:6 + len(sums)]))
    print("wrote " + path)


# ---------- setup / teardown ----------

def ask(q):
    return input(q + " [y/N] ").strip().lower() == "y"


def setup():
    if FAKE:
        print("fake: nothing to deploy")
        return
    have = {d["name"] for d in json.loads(az(["cognitiveservices", "account", "deployment", "list",
                                               "-g", RG, "-n", ACCOUNT, "-o", "json"]).stdout)}
    todo = [n for n in DEPLOYMENTS if n not in have]
    for n in todo:
        m, v, sku, cap = DEPLOYMENTS[n]
        print("will create deployment %s: %s %s %s, %dK TPM" % (n, m, v, sku, cap))
    if "router-quality" not in have:
        print("NOTE: router-quality deployment not found; the router lane won't run.")
    if todo and ask("create these deployments?"):
        for n in todo:
            m, v, sku, cap = DEPLOYMENTS[n]
            az(["cognitiveservices", "account", "deployment", "create", "-g", RG, "-n", ACCOUNT,
                "--deployment-name", n, "--model-name", m, "--model-version", v,
                "--model-format", "OpenAI", "--sku-name", sku, "--sku-capacity", str(cap)])
            print("  created " + n)
    print("setup done")


def prices():
    """Save every West US 3 Azure OpenAI GPT5 retail meter to prices-raw-gpt5.json (all pages).
    Claude reads that file and writes prices.json for the router models; then run report."""
    q = "armRegionName eq 'westus3' and productName eq 'Azure OpenAI GPT5'"
    url = "https://prices.azure.com/api/retail/prices?$filter=" + urllib.request.quote(q)
    items = []
    while url:
        status, _, raw = http("GET", url)
        if status != 200:
            print("prices API said %s; got %d meters so far" % (status, len(items)))
            break
        d = json.loads(raw)
        items += d.get("Items", [])
        url = d.get("NextPageLink")
    path = os.path.join(HERE, "prices-raw-gpt5.json")
    with open(path, "w") as f:
        json.dump(items, f, indent=1)
    print("saved %d meters to %s" % (len(items), path))


def status():
    for c in list_controls():
        p = c.get("properties") or {}
        print(c.get("name"), p.get("category"), p.get("amount"),
              ((p.get("filter") or {}).get("additionalInfo") or {}).get("values"),
              (p.get("timePeriod") or {}).get("startDate"))


def teardown():
    ours = [c["name"] for c in list_controls() if c.get("name", "").startswith("bud33-")]
    print("cost controls:", ours)
    print("deployments:", list(DEPLOYMENTS))
    if not ask("delete all of these?"):
        return
    for n in ours:
        delete_control(n)
        print("  deleted cap " + n)
    if not FAKE:
        for n in DEPLOYMENTS:
            az(["cognitiveservices", "account", "deployment", "delete", "-g", RG, "-n", ACCOUNT,
                "--deployment-name", n], check=False)
            print("  deleted deployment " + n)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd in ("setup", "cap", "run", "status", "teardown"):
        need_config()
    if cmd == "setup":
        setup()
    elif cmd == "cap":
        put_control(sys.argv[2])
    elif cmd == "run":
        lane = sys.argv[2]
        if lane not in LANES:
            raise SystemExit("lanes: " + ", ".join(LANES))
        Run(lane).go()
    elif cmd == "report":
        report(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "status":
        status()
    elif cmd == "prices":
        prices()
    elif cmd == "teardown":
        teardown()
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
