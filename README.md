# budget-test

Sends real traffic at a Microsoft Foundry cost control (a budget cap set to block usage) and counts what was actually spent, request by request, with its own clock and Microsoft's list prices.

Microsoft's Learn page for cost controls (preview, updated 18 November 2026) says they "count usage as requests run, so they can act before an overrun reaches your invoice." The same page has two warnings: "The request that crosses a threshold can still complete, so usage can end slightly above a threshold," and "If Foundry can't check a request against its cost controls in time, the request runs." I wanted to know what those two sentences cost.

Video: Does Azure's New AI Budget Cap Really Stop a Surprise Bill? I Tested It. (The Coderlog, YouTube)

## What I got

Every cap was $2, daily, "Block usage" at 100%, on its own deployment of GPT-6.1 Sol in West US 3. Every request asked for a 4,000-token answer, about $0.04 at list price.

| run | at once | spent | past the cap | answers sent after the first block that still ran |
|---|---|---|---|---|
| slow (one at a time) | 1 | $2.0042 | $0.0042 (0.2%) | 0 |
| flood1 | 48 | $3.8882 | $1.8882 | 0 (616 tries) |
| flood3 (fresh cap) | 48 | $3.8883 | $1.8883 | 0 |
| flood2 (the leaky run) | 48 | $5.7333 | $3.7333 | 45, all with no budget headers |
| model router | 12 | $3.7107 | $1.7107 | 18 |

One at a time, the last answer started with $0.035842 left and cost $0.0401. Foundry let it finish and blocked the next request.

In the floods, Foundry blocked the same instant my count crossed $2. 47 requests were already running, and all of them finished and were billed. So the most you go over is about the number of requests running at once times the most one request can cost: 48 x $0.0401 = $1.92, and I went over by $1.89.

In flood2 the cap took 10 min 42 s after I created it to show up on my requests. The first block came at $2.0455, and in the next minute 45 more requests went out and came back with a 200 and the full 4,000 tokens ($1.80). None of them carried Foundry's cost-control headers. Over the whole run, 63 of 143 answers had none. Foundry's own counter (`x-ms-available-pre-call-budget`) kept matching my count, unchecked answers included, so they were counted but not stopped. The kit stops trying 60 s after the first block, so I don't know how long that leak would have lasted.

I capped GPT-6.1 Sol six times. The two runs that leaked (flood2, and probe: $1.44 on a $0.50 cap) were the two where the cap took about 10 minutes to show up. In the four that held it took 0 to 4.3 minutes. That's my reading of six runs, not something Microsoft says. Microsoft says changes take effect "within 15 minutes."

Model router used six models. Answers from gpt-5-mini (0 of 16) and gpt-5.6-luna (0 of 11) never carried a budget header, and 43 of 70 answers went unchecked overall. It blocked at $2.21 by my count and finished at $3.71. Microsoft says model router is "not fully supported" and the cap "might not count all of model router's usage."

## What Azure billed

Cost Management, read the day after each run, billed GPT-6.1 Sol for exactly the tokens my script counted: 1,104,348 output and 12,536 input tokens on 1 December ($11.0686 both ways), and 872,127 output and 9,442 input on 2 December ($8.74 both ways). So the answers that got through after the block are on the bill. The router's gpt-5, gpt-5.4, gpt-5.5 and gpt-5.6-sol answers and the router fee also matched. Its gpt-5-mini and gpt-5.6-luna answers ($0.18, the two models the cap never checked) were still not on my bill 37 hours later, and I don't know why.

The Cost Control page in Foundry showed "Usage unavailable" next to every cap, because I never connected Application Insights. Blocking worked without it.

## Before you trust a cap

1. Set the cap to your real limit minus (requests you run at once x your biggest request). With a $50 limit and 50 requests at once that can cost $0.10 each, set the cap at $45.
2. Wait at least 15 minutes after you create or change a cap. Send one small request and check that it comes back with an `x-ms-applicable-policy-id` header before you send real traffic.
3. Keep a hard stop in your own code (`hardstop.py`). This is a preview with no SLA.
4. When a 429 has `x-ms-budget-cause: budget_exceeded`, stop. It says `Retry-After: 30`, but the budget only resets at `x-ms-budget-window-reset` (midnight UTC for a daily cap), so an SDK that retries 429s keeps hammering until then.

## Reading the headers

A budget block looks like this (from `results/flood2/first-block-429.txt`, the first block in the leaky run):

```
HTTP 429
Retry-After: 30
x-ms-allotted-budget: 2
x-ms-applicable-policy-id: /subscriptions/<guid>/resourceGroups/your-rg/providers/Microsoft.CognitiveServices/accounts/yourresource/costControls/bud33-flood2
x-ms-available-pre-call-budget: 0
x-ms-budget-cause: budget_exceeded
x-ms-budget-state: degraded
x-ms-budget-window-reset: 2026-12-03T00:00:00.0000000+00:00
x-ms-cost-control-type: Cost

{"error": {"message": "Budget exceeded for cost control.", "type": "too_many_requests", "code": "budget_exceeded"}}
```

A 200 the cap checked carries `x-ms-applicable-policy-id`, `x-ms-allotted-budget`, `x-ms-budget-state: normal`, `x-ms-cost-control-type` and `x-ms-available-pre-call-budget`, which is what Foundry thinks is left before that request. A 200 with none of them was never checked. A plain rate-limit 429 has no `x-ms-budget-cause`.

## Files

- `bud33.py` creates a cap on a deployment, waits until requests carry it, runs a lane until it blocks, keeps trying for 60 s, and writes the report. Python 3 standard library and the Azure CLI, nothing to install.
- `hardstop.py` is the hard stop for your own code: a spending limit that sets aside the worst case of every running request, a limit on how many run at once, and a stop on the budget 429.
- `prices.json` has the list prices for the models model router picked (West US 3, Global Standard, read 2 December 2026). The GPT-6.1 Sol price is in `bud33.py`.
- `fake/fake_foundry.py` is a stand-in for Foundry's chat endpoint and cost controls, so you can try both scripts without Azure or money.
- `results/` is my run, one folder per lane: `requests.jsonl` (every request with its send and finish time, status, tokens, my dollars and the Azure headers as received), `first-block-429.txt`, `cap-body.json` (what I sent to create the cap), `cap-response.json` and `SUMMARY.md`. `results/SUMMARY.md` has all lanes. GUIDs, my endpoint, resource group and resource name are masked. The extra folders are runs that went wrong and are kept as they were: `slow.day1-stopped-401.*` (the sign-in token expired at $1.64; the kit now refreshes it), `flood2.counted-old-usage.*` (blocked 6 seconds after the kit deleted flood1's cap on the same deployment) and `flood2.day1-cap-never-live.*` (a new cap that didn't show up in 20 minutes).

## Run it yourself

You need an Azure subscription, a Foundry resource where you're Owner or Contributor, GPT-6.1 Sol quota (about 300K tokens per minute for the floods), and the Azure CLI signed in (`az login`). Caps are made with the REST API (`api-version=2026-11-15-preview`), because the CLI I had (2.90) has no cost control command.

```
export BT_RG=<resource group>
export BT_ACCOUNT=<Foundry resource name>
python3 -I bud33.py setup          # creates sol-slow33 and sol-flood33, asks first
python3 -I bud33.py run probe      # $0.50 cap, 12 at once, about $1 and 5 minutes
python3 -I bud33.py run flood1     # $2 cap, 48 at once, about $4
python3 -I bud33.py run slow       # $2 cap, one at a time, about 70 minutes
python3 -I bud33.py report
python3 -I bud33.py teardown       # deletes the caps and deployments, asks first
```

Results go to `out/`. Each lane makes a fresh cap that starts now and deletes the kit's older cap on the same deployment. Daily caps reset at midnight UTC, so leave a lane enough time to finish before then. For the router lane, point `BT_ROUTER` at a model router deployment you already have. `BT_DEP=<deployment>` runs a lane on another deployment.

The kit stops sending when its own count over all lanes reaches `BT_CAP_USD` (default $40), when a lane reaches 3 times its cap plus $2 (router $5), or after 60 minutes (slow: 120). Requests already running still finish, which is the point of the test. All of my runs together, including a smoke test, came to $23.34 on my Azure bill.

Without Azure:

```
python3 -I fake/fake_foundry.py &
BT_FAKE=http://127.0.0.1:8733 BT_AFTER_BLOCK_S=5 python3 -I bud33.py run probe
python3 -I hardstop.py
```

`FAIL_OPEN=0.3 python3 -I fake/fake_foundry.py` makes the fake let 30% of over-cap requests through, like the leaky run.

## Limits of this test

One region (West US 3), one model plus one model router, seven capped runs over two days (1 and 2 December 2026), and a feature in public preview, so it can change.

## Sources

- Microsoft Learn, cost controls overview: https://learn.microsoft.com/en-us/azure/foundry/concepts/cost-controls
- Microsoft Learn, create cost controls: https://learn.microsoft.com/en-us/azure/foundry/how-to/create-cost-controls

MIT licence.
