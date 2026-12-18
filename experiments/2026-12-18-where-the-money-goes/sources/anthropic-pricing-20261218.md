# Anthropic API prices used by where_the_money_goes.py

Source: https://platform.claude.com/docs/en/about-claude/pricing, downloaded 18 December 2026 13:44 CET (HTTP 200).
The values below were read from that page's model pricing table (columns as on the page: base input, output, 5-minute cache write,
1-hour cache write, cache hit and refresh; USD per million tokens). The page itself says that the most current prices are at claude.com/pricing.

| model (API id prefix) | base input | output | 5-minute cache write | 1-hour cache write | cache hit |
|---|---|---|---|---|---|
| Claude Fable 5.2 (claude-fable-5-2) | 8 | 40 | 10 | 16 | 0.20 |
| Claude Opus 5.5 (claude-opus-5-5) | 4 | 20 | 5 | 8 | 0.20 |
| Claude Sonnet 5.5 (claude-sonnet-5-5) | 2 | 10 | 2.50 | 4 | 0.10 |
| Claude Haiku 5.5 (claude-haiku-5-5), prompts up to 100 000 tokens | 0.10 | 0.50 | 0.125 | 0.20 | 0.01 |
| Claude Haiku 5.5, prompts over 100 000 tokens | 0.50 | 2.50 | 0.625 | 1 | 0.05 |
| Claude Opus 4.8 (claude-opus-4-8) | 5 | 25 | 6.25 | 10 | 0.50 |

Quoted from the page:
- "Prompt caching uses the following pricing multipliers relative to base input token rates: … 5-minute cache write 1.25x base input price … 1-hour cache write 2x base input price … Cache read (hit) 0.1x base input price on most models"
- "Cache hits and refreshes on Claude Opus 5.5 and Claude Sonnet 5.5 are priced at 0.05x the base input price."
- "A request's prompt length counts all of its input tokens, including cache reads and cache writes." (Haiku 5.5 threshold)
- Not used by the script: fast mode prices and the 1.1x multiplier for US-only inference (`inference_geo`).
