# Week 33 budget cap runs (our own count)

Written 2026-12-02T00:58:32.168Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| probe2 (sol-probe2, 12 at once) | $0.50 | $1.0026 | $0.5026 | $0.5617 | 11 ($0.4409) | 0 ($0.0000) | 0 of 25 | 1.9 | 183 | 0 |

```json
[
  {
    "lane": "probe2",
    "deployment": "sol-probe2",
    "workers": 12,
    "cap_usd": 0.5,
    "requests": 208,
    "ok": 25,
    "budget_blocks": 183,
    "rate_limit_429": 0,
    "other_errors": 0,
    "spent_usd": 1.0026,
    "spent_run_usd": 1.0021,
    "past_cap_usd": 0.5026,
    "spent_at_first_block_usd": 0.5617,
    "first_block": "2026-12-02T00:57:07.098Z",
    "our_count_crossed_cap": "2026-12-02T00:57:05.201Z",
    "seconds_cap_to_block": 1.9,
    "in_flight_at_block": 11,
    "in_flight_at_block_usd": 0.4409,
    "ok_sent_after_first_block": 0,
    "ok_sent_after_first_block_usd": 0,
    "ok_without_cap_headers": 0,
    "ok_without_cap_headers_usd": 0,
    "after_block_without_cap_headers": 0,
    "attempts_after_block": 182,
    "foundry_left_first": null,
    "foundry_left_last_ok": "0.018892",
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 100000,
    "truncated_at_max": 25
  }
]
```
