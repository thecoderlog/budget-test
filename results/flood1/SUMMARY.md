# Week 33 budget cap runs (our own count)

Written 2026-12-01T17:15:06.832Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| flood1 (sol-flood33, 48 at once) | $2.00 | $3.8882 | $1.8882 | $2.0043 | 47 ($1.8840) | 0 ($0.0000) | 1 of 97 | 0.0 | 585 | 32 |

```json
[
  {
    "lane": "flood1",
    "deployment": "sol-flood33",
    "workers": 48,
    "cap_usd": 2.0,
    "requests": 714,
    "ok": 97,
    "budget_blocks": 585,
    "rate_limit_429": 32,
    "other_errors": 0,
    "spent_usd": 3.8882,
    "spent_run_usd": 3.8882,
    "past_cap_usd": 1.8882,
    "spent_at_first_block_usd": 2.0043,
    "first_block": "2026-12-01T17:13:44.608Z",
    "our_count_crossed_cap": "2026-12-01T17:13:44.605Z",
    "seconds_cap_to_block": 0.0,
    "in_flight_at_block": 47,
    "in_flight_at_block_usd": 1.884,
    "ok_sent_after_first_block": 0,
    "ok_sent_after_first_block_usd": 0,
    "ok_without_cap_headers": 1,
    "ok_without_cap_headers_usd": 0.0401,
    "after_block_without_cap_headers": 0,
    "attempts_after_block": 616,
    "foundry_left_first": "2",
    "foundry_left_last_ok": "0.075902",
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 388000,
    "truncated_at_max": 97
  }
]
```
