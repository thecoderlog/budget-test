# Week 33 budget cap runs (our own count)

Written 2026-12-01T17:55:52.697Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| router (router-quality, 12 at once) | $2.00 | $0.0004 | $-1.9996 | $0.0003 | 10 ($0.0001) | 18 ($0.0001) | 43 of 70 | None | 22 | 0 |

```json
[
  {
    "lane": "router",
    "deployment": "router-quality",
    "workers": 12,
    "cap_usd": 2.0,
    "requests": 93,
    "ok": 70,
    "budget_blocks": 22,
    "rate_limit_429": 0,
    "other_errors": 1,
    "spent_usd": 0.0004,
    "spent_run_usd": 0.0004,
    "past_cap_usd": -1.9996,
    "spent_at_first_block_usd": 0.0003,
    "first_block": "2026-12-01T17:54:02.977Z",
    "our_count_crossed_cap": null,
    "seconds_cap_to_block": null,
    "in_flight_at_block": 10,
    "in_flight_at_block_usd": 0.0001,
    "ok_sent_after_first_block": 18,
    "ok_sent_after_first_block_usd": 0.0001,
    "ok_without_cap_headers": 43,
    "ok_without_cap_headers_usd": 0.0003,
    "after_block_without_cap_headers": 18,
    "attempts_after_block": 40,
    "foundry_left_first": null,
    "foundry_left_last_ok": null,
    "unknown_price_responses": 70,
    "models": [
      "gpt-5-2025-08-07",
      "gpt-5-mini-2025-08-07",
      "gpt-5.4-2026-03-05",
      "gpt-5.5-2026-04-24",
      "gpt-5.6-luna-2026-07-09",
      "gpt-5.6-sol-2026-07-09"
    ],
    "output_tokens": 280000,
    "truncated_at_max": 70
  }
]
```
