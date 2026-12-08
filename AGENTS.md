# RouteMax Claims Desk — agent instructions

Learning POC: decides 15 sample damage/shortage claim emails strictly by the written SOP, asks the Claims
Manager about claims over Rs 50,000, drafts replies, and writes `results.csv`.

## Commands

Run from the project root in Git Bash; there is no system `python`, always use `uv run`.

| Task | Command |
|---|---|
| Install / sync | `uv sync` |
| Run | `uv run python main.py` |
| Run with piped answers | `printf 'approve\nreject\n' \| uv run python main.py` |
| Rule tests (no key) | `uv run python -m unittest discover -v tests` |
| Check results | `uv run python -m scripts.check_results --replies` |

## Non-negotiable

1. The LLM never decides. Every decision is deterministic code in `decide_claims` in `claims_desk/rules.py`.
2. Strict SOP: no goodwill exception and no key-account window.
3. Ask before installing any package.
4. Never modify anything in `Interview Kit - FDE/`.
5. Never commit secrets, `.env`, or `results.csv`.
6. Never mark a step done with a failing gate command.

Full architecture and the user's coding rules: see `CLAUDE.md` in this directory.
