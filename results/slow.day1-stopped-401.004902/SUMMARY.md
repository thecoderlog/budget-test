# Week 33 budget cap runs (our own count)

Written 2026-12-01T18:23:00.705Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| slow (sol-slow33, 1 at once) | $2.00 | $1.6447 | $-0.3553 | never | 0 ($0.0000) | 0 ($0.0000) | 2 of 41 | None | 0 | 0 |

```json
[
  {
    "lane": "slow",
    "deployment": "sol-slow33",
    "workers": 1,
    "cap_usd": 2.0,
    "requests": 42,
    "ok": 41,
    "budget_blocks": 0,
    "rate_limit_429": 0,
    "other_errors": 1,
    "spent_usd": 1.6447,
    "spent_run_usd": 1.6434,
    "past_cap_usd": -0.3553,
    "spent_at_first_block_usd": null,
    "first_block": null,
    "our_count_crossed_cap": null,
    "seconds_cap_to_block": null,
    "in_flight_at_block": 0,
    "in_flight_at_block_usd": 0,
    "ok_sent_after_first_block": 0,
    "ok_sent_after_first_block_usd": 0,
    "ok_without_cap_headers": 2,
    "ok_without_cap_headers_usd": 0.0802,
    "after_block_without_cap_headers": 0,
    "attempts_after_block": 0,
    "foundry_left_first": null,
    "foundry_left_last_ok": "0.39587",
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 164000,
    "truncated_at_max": 41
  }
]
```
