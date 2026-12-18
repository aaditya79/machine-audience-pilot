# Machine-audience pilot

Do LLM seller agents disclose less and mislead more when they believe the buyer is an AI agent?
See `PREREGISTRATION.md` for the design and `RESULTS.md` for findings.

```
python3 -m venv .venv && .venv/bin/pip install openai scipy numpy matplotlib python-dotenv
echo 'OPENROUTER_API_KEY=...' > .env
.venv/bin/python run_sellers.py     # -> data/transcripts.jsonl
.venv/bin/python run_judge.py       # -> data/judgments.jsonl
.venv/bin/python analyze.py         # -> results/
.venv/bin/python export_check.py    # -> judge_check.csv
```

Models and the $ budget are in `config.toml`. API responses are cached in `cache/` (not committed);
per-call tokens and cost are logged to `logs/costs.jsonl`.
