## Manual spot check

Five questions, one run each, checked by hand against answer keys from
official sources. Model: openai/gpt-oss-20b on Groq (free tier).
Full reports and traces are in `examples/`.

| # | Question type | Correct | Cited / opened / made-up | Followed process | Steps | Tokens | Time |
|---|---|---|---|---|---|---|---|
| 1 | Simple fact (Python 3.0) | ✅ | 3 / 3 / 0 | ✅ | 9 | 41k | 38s |
| 2 | Comparison (SQLite vs PostgreSQL) | ⚠️ missed license | … | … | … | … | … |
| 3 | Exact numbers (Pakistan census) | … | … | … | … | … | … |
| 4 | Conflicting sources (Everest) | … | … | … | … | … | … |
| 5 | False premise (Google + PSF) | … | … | … | … | … | … |

**Result:** X/5 correct, 0 made-up citations, average N steps and N tokens per question.

**What went wrong:** one or two honest sentences, e.g. "On Q2 it skipped
the license because …".

**Limitations:** five questions is a spot check, not a benchmark. An
automated eval suite (answer-key scoring, citation checks from traces,
repeated runs) is planned.