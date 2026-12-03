# Week 33 budget cap runs (our own count)

Written 2026-12-01T17:03:23.245Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|
| probe (sol-flood33, 12 at once) | $0.50 | $1.4442 | $0.9442 | $0.5623 | 11 ($0.4409) | 11 ($0.4409) | 4.0 | 30 | 0 |

```json
[
  {
    "lane": "probe",
    "deployment": "sol-flood33",
    "workers": 12,
    "cap_usd": 0.5,
    "requests": 66,
    "ok": 36,
    "budget_blocks": 30,
    "rate_limit_429": 0,
    "other_errors": 0,
    "spent_usd": 1.4442,
    "spent_run_usd": 1.443,
    "past_cap_usd": 0.9442,
    "spent_at_first_block_usd": 0.5623,
    "first_block": "2026-12-01T17:01:27.683Z",
    "our_count_crossed_cap": "2026-12-01T17:01:23.655Z",
    "seconds_cap_to_block": 4.0,
    "in_flight_at_block": 11,
    "in_flight_at_block_usd": 0.4409,
    "ok_sent_after_first_block": 11,
    "ok_sent_after_first_block_usd": 0.4409,
    "foundry_left_first": null,
    "foundry_left_last_ok": null,
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 144000,
    "truncated_at_max": 36
  }
]
```
