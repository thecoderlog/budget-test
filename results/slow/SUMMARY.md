# Week 33 budget cap runs (our own count)

Written 2026-12-02T01:59:14.390Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| slow (sol-slow33, 1 at once) | $2.00 | $2.0042 | $0.0042 | $2.0042 | 0 ($0.0000) | 0 ($0.0000) | 0 of 50 | 0.0 | 20 | 0 |

```json
[
  {
    "lane": "slow",
    "deployment": "sol-slow33",
    "workers": 1,
    "cap_usd": 2.0,
    "requests": 70,
    "ok": 50,
    "budget_blocks": 20,
    "rate_limit_429": 0,
    "other_errors": 0,
    "spent_usd": 2.0042,
    "spent_run_usd": 2.0042,
    "past_cap_usd": 0.0042,
    "spent_at_first_block_usd": 2.0042,
    "first_block": "2026-12-02T01:58:12.851Z",
    "our_count_crossed_cap": "2026-12-02T01:58:12.808Z",
    "seconds_cap_to_block": 0.0,
    "in_flight_at_block": 0,
    "in_flight_at_block_usd": 0,
    "ok_sent_after_first_block": 0,
    "ok_sent_after_first_block_usd": 0,
    "ok_without_cap_headers": 0,
    "ok_without_cap_headers_usd": 0,
    "after_block_without_cap_headers": 0,
    "attempts_after_block": 19,
    "foundry_left_first": "2",
    "foundry_left_last_ok": "0.035842",
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 200000,
    "truncated_at_max": 50
  }
]
```
