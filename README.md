# Canon: one memory, every coding agent

**Theme 1 · Coding agents and ADLC.** Team standards and architecture decisions live in one Meko datapack (`canon-orders-service`). Claude Code, Codex, Cursor and OpenCode connect to it through Meko's official installer; a decision made in one tool's session is followed by the next tool automatically; a review agent checks every change against the team's memory.

![Canon](docs/screenshots/canon.png)

| Brief objective | How Canon does it |
|---|---|
| Codify the project | 4 ADRs + style guide → knowledge base (`kb.seed` via `memory_promote`); decisions → memory (`DECISION [D-nnn]`) |
| Work across tools | `python -m canon.cli connect --client claude-code,codex,cursor,opencode --repo <path>` runs Meko's official installer (`npx @yugabytedb/meko-mcp`, which registers and validates the server in each tool), then adds a team-rules block (`CLAUDE.md`, `AGENTS.md`, `.cursor/rules/*.mdc`) pointing every tool at the same datapack with agent ids `<client>:<repo>`. `--manual` writes the same configs by hand. `canon verify` asks each tool's own CLI whether Meko is connected |
| Learn once, apply everywhere | Session 1 (Claude Code): the tech lead bans `requests` (decision D-001), Claude Code saves it once. Session 2 (Cursor): the planner retrieves D-001 and the code uses `httpx` with a timeout, with no prompt from anyone |
| Run the lifecycle | 6 tickets: plan (retrieve standards) → code → review agent → human review → merge (merged code stored as an artifact); every step traced |
| Encouraged: review agent | `python -m canon.cli review --diff my.patch` (or `git diff | ... --diff -`) checks added lines against standards and decisions from Meko; exit code 1 on findings |
| Lifecycle gates | `canon install-hook --repo <path>` adds a git pre-commit hook that blocks commits with findings; `ci/canon-review.yml` runs the same review on every pull request |

## Results (same 6 tickets; full team rule set)

| | Without Meko (each tool's own rules file) | With Meko |
|---|---:|---:|
| Violations in first drafts | 9 | **1** (the new decision, before it existed) |
| Rework cycles | 6 | 1 |
| Human corrections | 9 | 1 |
| Repeated corrections | 3 | **0** |
| Rules followed by both agents | 14% | **86%** |

**Live on hosted Meko** (Standard tier, Nov 28, 2026, [log](docs/live/canon-live-2026-11-28.log)): identical numbers (violations 9 → 1, repeated corrections 3 → 0, rules followed by both agents 14% → 86%) in its own datapack. An earlier live run also matched; Cursor's ORD-106 trace cites "D-001 ← memory f8de73b0 by claude_code:orders-service".

The scoreboard above comes from deterministic stand-in agents that follow exactly the rules they retrieved, so the numbers are reproducible. The connection to the real tools is verified separately:

## Verified with the real tools (2026-11-25, [log](docs/live/coding-agents-connect.log))

On a fresh `orders-service` git repo, with Claude Code 2.1, Codex CLI 0.172, OpenCode 1.18 and Cursor's config:

| Step | Result |
|---|---|
| `canon connect --client claude-code,codex,cursor,opencode` | Meko's installer: connectivity, all 57 tools and canary search ✓ for each of the 4 clients; config ✓ for Codex, Cursor and OpenCode (Claude Code's config check failed, but `canon verify` shows it connected) |
| `canon verify` → `claude mcp list` | `meko: https://mcp.mekodata.ai/mcp (HTTP) - ✓ Connected` |
| `canon verify` → `codex mcp list` | `meko … enabled`, bearer token from `MEKO_API_KEY` |
| `canon verify` → `opencode mcp list` | `✓ meko connected` |
| Cursor | no CLI to query; installer validation passed |
| `git commit` with float money, `print()`, `requests` | pre-commit hook blocked it: ADR-001, STYLE-LOG and D-001 (run against the local Meko stand-in to save quota; D-001 exists only as a memory, not in any file) |

End-to-end sessions with a live model in real Claude Code and OpenCode are below (Cursor has no headless mode, so its session is the dashboard replay).

## Run it with your own Claude Code and Cursor
```bash
python -m canon.cli connect --client claude-code,cursor --repo ~/code/orders-service
python -m canon.cli verify --repo ~/code/orders-service
python -m canon.headless          # seeds the standards and decision D-001 into Meko
```
1. In Claude Code, in the repo: "Add a loyalty-points endpoint that notifies the partner API." It calls `context_search`, finds ADR-001/D-001, and uses `Decimal` + `httpx`. Then tell it: "From now on, all retries use tenacity." It saves `DECISION [D-002]`.
2. In Cursor, same repo: "Add a refunds webhook with retries." Cursor's `context_search` returns D-002 from Claude Code's memory, and it uses tenacity without being told.
3. `git commit`: the hook runs `canon review` against both decisions.

## Run
```bash
uvicorn canon.server:app --port 8001     # or: python -m canon.headless
```

## Demo video
[docs/demo/canon.mp4](docs/demo/canon.mp4) (3:28, narrated, captions also in [canon.srt](docs/demo/canon.srt)):

| Time | What it shows |
|---|---|
| 0:00 | The problem, and the idea: one Meko datapack for every coding agent |
| 0:36 | The dashboard, step by step: codify, Claude Code session, Cursor session, baseline, PR review, then one ticket opened |
| 1:46 | The real tools, from the logs in `docs/live/`: `canon connect` and `canon verify`, Claude Code saving D-002, OpenCode on another branch following it, the pre-commit hook blocking a commit |
| 2:55 | Live results on hosted Meko with Claude, the limits, and where to find the code |

The dashboard part is recorded on the local Meko stand-in, so anyone can regenerate it; its numbers are the offline run's. The terminal scenes are excerpts of the real transcripts.
```bash
python scripts/demo_video.py          # add --live to record against hosted Meko and the model
```
Narration is in `docs/demo/narration.json`. The voice is Piper (`pip install piper-tts`, set `PIPER_VOICE` to an .onnx voice), or espeak-ng if Piper is not installed. Needs ffmpeg and playwright's Chromium.

Shot list for a longer hand-recorded version:
1. Problem: three tools, three drifting rules files (0:00–0:30).
2. `canon connect` + `canon verify` for Claude Code and Cursor; show the installer's ✓ checks (0:30–1:00).
3. Codify → Session 1: open ORD-103, the tech lead's correction, the `save team decision` memory write (1:00–2:00).
4. Session 2: open ORD-106 (Cursor): the planner step lists D-001 from Claude Code's memory; clean draft (2:00–2:45).
5. Baseline + scoreboard; `canon review` on the sample PR flags D-001, which exists only in memory (2:45–3:45).


## Setup

```bash
pip install -r requirements.txt
python -m pytest -q                              # no keys needed
uvicorn canon.server:app --port 8001         # dashboard at http://localhost:8001
python -m canon.headless                        # or headless, printing the metrics
```

Open the dashboard, press the numbered steps left to right, then click any item. The timeline shows every agent step (retrievals, memory writes, access denials, tool calls) with timing and tokens. **Replay from Meko trace** re-runs the decision from the trace stored in Meko, and **Raw Meko trace** shows `conversation_get`.

**Connect real Meko.** `cp .env.example .env` and set `MEKO_API_KEY` (from your Meko account → API keys). The app then uses hosted Meko and creates its datapacks on first use. `ANTHROPIC_API_KEY` is optional: with it, agents that write text use Claude and real token usage is recorded. `DATABASE_URL` (YugabyteDB/Postgres, see `docker-compose.yml`) is optional for the app's own tables; SQLite otherwise. On a Free-tier account that can't create more datapacks, map them onto an existing one: `MEKO_DATAPACK_MAP="*=meko_default_datapack"`.

## Two real coding agents, one Meko memory (Nov 30, 2026)

Not simulated: the real **Claude Code** (2.1, `claude -p`) and the real **OpenCode** (1.18, `opencode run`), both on `claude-sonnet-5-5`, both connected to the hosted `canon-orders-service` datapack by `canon connect` (Meko's official installer), on a real `orders-service` FastAPI repo.

| | Claude Code · ORD-201 loyalty points | OpenCode · ORD-202 refunds webhook |
|---|---|---|
| First Meko calls | `conversation_create` → `context_search` → `knowledgebase_search` | `conversation_create` → `context_search` → `knowledgebase_search` |
| Team decision | The tech lead's prompt adds "every outbound HTTP call retries with tenacity". Claude Code saves it with `memory_add` as **`DECISION [D-002]`** | The ticket says nothing about retries. OpenCode retrieves D-002 from Meko and applies it: `@retry(stop=stop_after_attempt(3), wait=wait_exponential(...))`, and adds `tenacity` to requirements |
| Standards followed | Decimal money, structlog, httpx with timeout=10 (D-001) | The same, plus ADR-004 ids: the first `canon review` flagged `uuid.uuid4()`; OpenCode looked up ADR-004 in Meko, added `app/ids.py` (UUIDv7 `new_id()`) and re-reviewed clean |
| `canon review` | 0 findings | 1 → 0 findings |

**How we made sure D-002 came from Meko.** OpenCode ran in a separate branch cut before ORD-201 was merged: no `loyalty.py`, no mention of tenacity in the code, requirements or rules files. The only copy of D-002 was the memory Claude Code saved in Meko. Caveat: the branch's *committed* requirements file still listed tenacity; only the working copy the agent read had it removed. OpenCode noticed the mismatch itself.

The first attempt also found a real bug: Canon's rules block gave the datapack's *name* as `datapack_id`, and hosted Meko needs its UUID. Claude Code refused to save the decision anywhere else and reported the error. `canon connect` now resolves the UUID and writes it into the rules files.

Transcripts: [Claude Code](docs/live/claude-code-session-2026-11-30.log), [OpenCode](docs/live/opencode-session-2026-11-30.log). The code each agent wrote is in [docs/real-agents](docs/real-agents).

To run the same with your tools: `canon connect --client claude-code,opencode --repo <repo>`, then `claude -p "<ticket>"` and `opencode run "<ticket>"` in that repo. Cursor works the same way through its own config (`--client cursor`), but it has no headless mode to script.

## Review with Semgrep

`canon review` runs the team rules as [Semgrep](https://semgrep.dev) rules ([canon/semgrep/team-rules.yml](canon/semgrep/team-rules.yml)) on the changed files, and keeps findings on added lines. Semgrep reads the code structurally, so docstrings, comments, `isinstance(x, float)` guards and error messages that *mention* a rule never match. That was the regex check's weak spot once a real model started writing docstrings that cite the rules. Without Semgrep installed, or without the files present, it falls back to the regex check (comments and docstrings blanked). The pre-commit hook and the GitHub Action use the same command, and the output says which engine ran.

## Live with Claude on hosted Meko

Nov 29, 2026: hosted Meko (Standard tier) plus `claude-sonnet-5-5`, every model call real (0 fallbacks), [log](docs/live/canon-live-claude-2026-11-29.log).

| | Without Meko | With Meko |
|---|---:|---:|
| Violations in first drafts | 4 | **1** |
| Rework cycles | 6 | **2** |
| Human corrections | 6 | **1** |
| Rules followed by both agents | 71% | **100%** |

Twelve model calls wrote twelve route modules, and the review check scored the model's real code. Running the real model also exposed a reviewer bug, now fixed: it flagged compliant code because the model's docstrings *mentioned* the rules ("never float", "no print()"). The check now ignores comments and docstrings, and ADR-001 matches float used as a type or conversion, not a guard that rejects floats.

## Models

With `ANTHROPIC_API_KEY` set, agents call Claude (`claude-sonnet-5-5` by default; set `LLM_MODEL` to change it). Here the model writes each route module from the ticket and the team rules it retrieved from Meko. What stays deterministic, so results are auditable and replayable: the review check (regexes over code, with comments and docstrings blanked), the rules and decisions themselves, and the scoreboard.

Without a key, each model call is replaced by deterministic text built from the same retrieved context, and tokens are estimated from the exact prompt. Every run with a key ends with a line like `llm: claude-sonnet-5-5 · 96 model calls · 0 fallbacks`. Any call that failed is counted as a fallback and its error is shown, never hidden. Extended thinking is off for these short, structured turns (`LLM_THINKING=1` turns it on).

## How it's built

```
canon/        the agents, data, app, dashboard server, headless runner, tests
mekokit/       the Meko layer: MCP client, typed Meko client, local stand-in with Meko's tool surface (tests and keyless
               runs), per-agent datapack scopes and roles, decision traces (one Meko conversation per decision),
               knowledge seeding, plain-English explanations, Postgres in the datapack (AMP), token accounting, dashboard
tests/         tests for mekokit
scripts/       screenshots.py: runs the dashboard and captures docs/screenshots/canon.png
```

Offline runs use `mekokit`'s local stand-in, which implements Meko's tool names and the response shapes verified on hosted Meko. Live runs use the same code against `https://mcp.mekodata.ai/mcp` (logs in [docs/live](docs/live)).

## What running on hosted Meko taught us

All of these are handled in `mekokit` and pinned by tests against the local stand-in:

1. **Stored turns become memories.** Meko auto-extracts memories from conversation turns, and memory search spans every agent in a datapack. Traces therefore live in a separate `canon-traces` datapack, and evidence only counts if it carries our metadata `kind`, or comes from one of our agents and *starts with* our header (extracted text can quote headers).
2. **`context_search`'s knowledge bucket came back empty for promoted knowledge**, while `knowledgebase_search` found it; the client falls back automatically and labels it. Hosted KB search also trims results relative to the best match, so agents query per concern.
3. **Document upload never indexed** (S3 upload accepted, document stayed `awaiting_upload`), while `memory_promote` makes content searchable immediately, so knowledge is seeded via promote.
4. **Response shapes differ by tool**: `memory_add` takes metadata as a JSON string; `memory_get_all` returns `memories` / `promoted_memories` with `data` and no metadata; tool results can be JSON text inside `structuredContent`; `conversation_get` returns JSON already parsed.
5. **Eventual consistency**: new conversations can 404 for seconds; new memories take seconds to become searchable. Writes retry with backoff; agents keep a write-through view of their own recent writes.
6. **`memory_delete_all` removes ~1 row per call**, so reset deletes by id in parallel.
7. **`conversation_add_message` is accepted asynchronously**: a trace read right after writing can miss the last messages (an audit read 7 s after billing found 0 of 5 denials; re-read later, 5 of 5). `from_meko` now waits until Meko holds every step that was written.
8. **Each API key is rate-limited.** Eight apps running at once got `PAT_RATE_LIMITED` ("retry after 60s"). The client now waits the time Meko asks for and retries.
9. **`context_search` only searches the current conversation.** Its conversation bucket came back empty for earlier sessions that were stored in the same datapack. Recalling past conversations now lists the datapack's conversations and reads them (`recall_conversations`). Meko does extract memories from those turns automatically, and memory search finds them.
10. **Long write runs meet gateway errors.** Writing about 3,600 customer-memory updates hit a `502 Bad Gateway` once and a dropped connection once. The client now retries those for calls that are safe to repeat (searches, reads, updates), but not for adds, where a retry could create a duplicate.

## Meko plan limits

The live runs of Nov 28, 2026 used the **Standard** tier (50 datapacks, 10,000 conversations, 30,000 memory adds; mekodata.ai/pricing). The notes below are from the Free tier, where development started.


Free accounts can create 10 datapacks **over the account's lifetime** (deleting datapacks does not free slots: measured) and get 1,000 lifetime calls each for `conversation_add_message`, `context_search`, `memory_search` and `knowledgebase_search` (Meko docs). Traces are therefore written as **one Meko message per decision** containing every step (set `MEKO_TRACE_MODE=step` for one message per step). One full live pass of all eight apps needs about 18 datapacks and ~460 trace messages, ~345 `context_search`, ~250 `memory_search` calls. Before recording all eight live, upgrade to Standard or ask Yugabyte (Discord) for hackathon credits; or use `MEKO_DATAPACK_MAP="*=<existing datapack>"` to run apps inside one existing datapack (at the cost of server-side separation and some retrieval quality).

## Notes

- All data is synthetic. Any ground-truth labels are used only for scoring; agents never see them.
- Without an LLM key, agents are deterministic: they build the real prompts, retrieve from Meko and follow its context, but generation is rule- or template-based, and tokens are estimated from the exact prompts. The effect of shared context is measured the same way with or without a model.
