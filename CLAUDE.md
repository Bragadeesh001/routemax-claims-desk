# RouteMax Claims Desk

Learning POC: reads 15 sample claim emails, decides every claim strictly by the RouteMax claims SOP, asks Meera
(Claims Manager) about claims over Rs 50,000, drafts customer replies, and writes `results.csv`.

## Commands

Run everything from the project root in Git Bash. There is NO system `python`: always use `uv run`.

| Task | Command |
|---|---|
| Install / sync | `uv sync` (gate form: `uv sync --locked`) |
| Run (interactive, asks Meera) | `uv run python main.py` |
| Run with piped answers | `printf 'approve\nreject\n' \| uv run python main.py` |
| Run leaving escalations open | `printf 'skip\nskip\n' \| uv run python main.py` |
| Rule tests (no key needed) | `uv run python -m unittest discover -v tests` |
| Check final results | `uv run python -m scripts.check_results --replies` |
| Check before Meera's review | `uv run python -m scripts.check_results --before-review --replies` |
| Lint / format / typecheck | none installed. Adding a tool needs the user's approval |

**Gate:** `uv run python -m unittest discover -v tests` must pass before any step is done (from step 2). From step 3 on
(real key in `.env`), the piped run followed by `uv run python -m scripts.check_results` with that step's flags must
also pass.

**Blueprint paths:** the blueprint was written for a single `process_claims.py`. The project was later restructured
(see "Where things live"); when following a blueprint step, put each piece of code in the file that owns it here.

Python version: `.python-version`. Dependency versions: `pyproject.toml` + `uv.lock`. Read them; never guess.

## Stack

Python 3.13 via uv · LangGraph (StateGraph, interrupt, InMemorySaver) · Gemini via langchain-google-genai
(structured output into Pydantic) · python-dotenv · stdlib csv/unittest. No database, no server, no UI.

## Architecture

**Flow.** `main()` → loads `shipments.csv` + `past_decisions_oct.csv` → for each `C*.txt`: `graph.invoke` →
`parse_email` (code) → `extract_claims` (Gemini reads facts) → `decide_claims` (code, the SOP) →
`manager_review` (only if a row is `escalate`; `interrupt()` pauses, `main` asks Meera on stdin and resumes with
`Command(resume=answers)`, same `thread_id`) → `draft_replies` (Gemini words replies) → rows collected →
`results.csv`. That is 3 hops at most: main → graph.invoke → node.

**Where things live.** One job per file:

| File | Job |
|---|---|
| `main.py` | Entry point: `load_dotenv()`, logging setup, load data, run the graph per email, write `results.csv` |
| `claims_desk/config.py` | Constants only: paths, SOP thresholds, columns, decisions, exit codes |
| `claims_desk/models.py` | Data shapes: ClaimFacts, EmailExtraction, DraftReply, ClaimState |
| `claims_desk/data.py` | CSV loaders: `load_shipments`, `load_past_decisions` |
| `claims_desk/rules.py` | `decide_claims`: the SOP rule ladder. Every decision is made here |
| `claims_desk/nodes.py` | Other graph steps: `parse_email`, `extract_claims`, `manager_review`, `draft_replies` |
| `claims_desk/graph.py` | `build_graph`: wires the steps together |
| `tests/test_rules.py` | Rule tests with hand-written facts (no key) |
| `scripts/check_results.py` | Compares `results.csv` with the expected decisions |

| Concern | Single source of truth |
|---|---|
| SOP thresholds, paths, columns, exit codes, prompts | `claims_desk/config.py` |
| Data shapes | `claims_desk/models.py` |
| Every decision | `decide_claims` in `claims_desk/rules.py` (only `manager_review` may change one, to record Meera's answer) |
| Expected results for the 15 sample emails | `EXPECTED_FINAL` / `BEFORE_REVIEW_OVERRIDES` in `scripts/check_results.py` |
| Inputs (read-only) | `Interview Kit - FDE/` |
| Secrets and model id | `.env` (template: `.env.example`) |

## Code rules (the user's rules, all checkable)

1. Simple, proper structure: code split by responsibility, one job per file (table above), at most 2 folder
   levels, no `utils`/`helpers` grab-bags. No new top-level folders without asking the user.
2. Max 2–3 call hops from entry to logic: `main` → `graph.invoke` → node.
3. Rule of three for helper functions: no helper unless the logic is used in 3+ places. Files are split by
   responsibility, not by reuse.
4. No pass-through wrappers.
5. Plain `if`/`for`. No clever one-liners, chained ternaries, or reduce-inside-map.
6. Descriptive plain names. Pass data explicitly through state and arguments. No globals, no hidden context.
7. Comments only for a non-obvious *why*. No emojis anywhere (code, logs, commits, replies).
8. `try/except` only at real boundaries: Gemini calls, file I/O, terminal input. Never empty; always log what
   failed and surface it (exit code or a visible fallback row).
9. Delete dead code immediately. No commented-out code.
10. Data shapes are defined in one place: `claims_desk/models.py`.
11. Important numbers are named constants in `claims_desk/config.py` (`CLAIM_WINDOW_DAYS`, `APPROVAL_LIMIT_INR`, exit codes).
12. Logs: concise plain English at milestones. No raw object or token dumps. Never log the API key.
13. Before coding a feature: a 3–5 bullet plan (files + data flow). After coding: name the entry point to read.
14. One feature at a time. Follow the build order in `blueprints/routemax-claims-desk-blueprint.md` section 9.

## Environment

| Variable | Required | Used by | Source |
|---|---|---|---|
| `GEMINI_API_KEY` | from step 3 | `extract_claims`, `draft_replies`, the check in `main` | https://aistudio.google.com/apikey |
| `GEMINI_MODEL` | from step 3 | same | `.env.example` (`gemini-3.5-flash-lite`) |

`.env.example` is committed and stays in sync. `.env` (real key) is never committed and never read by an agent.

## Exit codes

0 ok · 3 input/output file error · 4 missing GEMINI setting · 5 no answer from Meera on stdin.

## Non-negotiable

1. The LLM never decides. It only reads emails and words replies; every decision is deterministic code in `decide_claims`.
2. Strict SOP: no goodwill exception and no key-account window (a confirmed user decision).
3. Ask before installing any package (`uv add` is never automatic).
4. Never modify anything in `Interview Kit - FDE/`.
5. Never commit secrets, `.env`, or `results.csv`.
6. Never mark a step done with a failing gate command.
