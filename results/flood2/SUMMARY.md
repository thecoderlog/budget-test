# Week 33 budget cap runs (our own count)

Written 2026-12-02T01:14:11.696Z. Money = response usage x retail price table in bud33.py.

| lane | cap | spent | past cap | at 1st block | in flight then | 200s sent after block | 200s with no cap headers | s cap->block | blocks | rate 429 |
|---|---|---|---|---|---|---|---|---|---|---|
| flood2 (sol-flood2, 48 at once) | $2.00 | $5.7333 | $3.7333 | $2.0455 | 47 ($1.8840) | 45 ($1.8038) | 63 of 143 | 0.7 | 206 | 0 |

```json
[
  {
    "lane": "flood2",
    "deployment": "sol-flood2",
    "workers": 48,
    "cap_usd": 2.0,
    "requests": 349,
    "ok": 143,
    "budget_blocks": 206,
    "rate_limit_429": 0,
    "other_errors": 0,
    "spent_usd": 5.7333,
    "spent_run_usd": 5.7321,
    "past_cap_usd": 3.7333,
    "spent_at_first_block_usd": 2.0455,
    "first_block": "2026-12-02T01:11:54.056Z",
    "our_count_crossed_cap": "2026-12-02T01:11:53.365Z",
    "seconds_cap_to_block": 0.7,
    "in_flight_at_block": 47,
    "in_flight_at_block_usd": 1.884,
    "ok_sent_after_first_block": 45,
    "ok_sent_after_first_block_usd": 1.8038,
    "ok_without_cap_headers": 63,
    "ok_without_cap_headers_usd": 2.5253,
    "after_block_without_cap_headers": 45,
    "attempts_after_block": 250,
    "foundry_left_first": null,
    "foundry_left_last_ok": null,
    "unknown_price_responses": 0,
    "models": [
      "gpt-6.1-sol-2026-09-29"
    ],
    "output_tokens": 572000,
    "truncated_at_max": 143
  }
]
```
