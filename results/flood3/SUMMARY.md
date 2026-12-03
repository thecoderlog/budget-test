# Week 33 budget cap runs (our own count)

Written 2026-12-01T17:41:07.606Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| flood3 (sol-flood33, 48 at once) | $2.00 | $3.8883 | $1.8883 | $2.0044 | 47 ($1.8840) | 0 ($0.0000) | 0 of 97 | 0.0 | 591 | 32 |

```json
[
  {
    "lane": "flood3",
    "deployment": "sol-flood33",
    "workers": 48,
    "cap_usd": 2.0,
    "requests": 720,
    "ok": 97,
    "budget_blocks": 591,
    "rate_limit_429": 32,
    "other_errors": 0,
    "spent_usd": 3.8883,
    "spent_run_usd": 3.8881,
    "past_cap_usd": 1.8883,
    "spent_at_first_block_usd": 2.0044,
    "first_block": "2026-12-01T17:39:46.729Z",
    "our_count_crossed_cap": "2026-12-01T17:39:46.704Z",
    "seconds_cap_to_block": 0.0,
    "in_flight_at_block": 47,
    "in_flight_at_block_usd": 1.884,
    "ok_sent_after_first_block": 0,
    "ok_sent_after_first_block_usd": 0,
    "ok_without_cap_headers": 0,
    "ok_without_cap_headers_usd": 0,
    "after_block_without_cap_headers": 0,
    "attempts_after_block": 622,
    "foundry_left_first": "2",
    "foundry_left_last_ok": "0.035784",
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 388000,
    "truncated_at_max": 97
  }
]
```
