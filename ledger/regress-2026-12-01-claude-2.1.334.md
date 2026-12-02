# Regression check 2026-12-01-claude-2.1.334

Claude Code 2.1.334, sample 6 tasks per family, seed 1, alpha 0.05.

Fixed prefix of a trivial Haiku call (input + cache write + cache read; MCP servers skipped): 22097, 22057 tokens.

| Family | Default | Sample | Successes | Decided rate (95% CI) | P(this few) | Verdict | Cost $ |
|---|---|---|---|---|---|---|---|
| web_research | haiku low | 6 | 5 | 76/78 (0.91-0.99) | 0.43 | ok | 0.137 |
| research_synthesis | sonnet low | 6 | 4 | 12/12 (0.76-1.00) | 0.45 | ok | 0.765 |
