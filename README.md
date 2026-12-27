# Canon: one memory, every coding agent

**Theme 1 · Coding agents and ADLC.** Team standards and architecture decisions live in one Meko datapack (`canon-orders-service`). Claude Code, Codex, Cursor and OpenCode connect to it through Meko's official installer; a decision made in one tool's session is followed by the next tool automatically; a review agent checks every change against the team's memory.

**For enterprises:** [Canon for Enterprise](#canon-for-enterprise) adds what a company needs before it lets one memory steer every agent:
- **Layers:** org → team → repo, each its own Meko datapack, with mandatory org policies.
- **Approval:** agents can only *propose* decisions; an owner approves them.
- **Trust:** agents obey a decision only if the ledger approved it and its text still hashes to the approved version, so poisoned memories are quarantined.
- **Exceptions and evidence:** waivers expire, and every review records the rule-set version it was checked against.

The business case is in [docs/BUSINESS.md](docs/BUSINESS.md); the pitch deck is [docs/Canon-pitch-deck.pdf](docs/Canon-pitch-deck.pdf).

**For defense and post-quantum migration:** the [defense profile](#defense-and-post-quantum-cryptography) turns NSA's CNSA 2.0 and NIST's post-quantum standards (FIPS 203/204/205, NIST IR 8547) into mandatory org rules that every coding agent follows. It adds `canon cbom`, a CycloneDX cryptographic inventory, and an offline mode for air-gapped networks.

**Key tools:** **Semgrep** (team rules generated from the decisions in Meko) · **Claude Code** and **OpenCode** (real coding-agent sessions sharing one memory).

**Live demo:** [rokit12.github.io/Canon/](https://rokit12.github.io/Canon/). It's a recorded run on hosted Meko with Claude: click the numbered steps to replay what the agents did, and open any item to see its Meko decision trace. To run it live, follow [Setup](#setup).

## Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Canon for Enterprise](#canon-for-enterprise)
4. [Defense and post-quantum cryptography](#defense-and-post-quantum-cryptography)
5. [Results](#results-same-6-tickets-full-team-rule-set)
6. [Retrieval quality and Meko self-learning](#retrieval-quality-and-meko-self-learning)
7. [Live with Claude on hosted Meko](#live-with-claude-on-hosted-meko)
8. [Verified with the real tools](#verified-with-the-real-tools-2026-11-25-log)
9. [Two real coding agents, one Meko memory](#two-real-coding-agents-one-meko-memory-nov-30-2026)
10. [Demo video](#demo-video)
11. [Run](#run)
12. [Setup](#setup)
13. [Run it with your own Claude Code and Cursor](#run-it-with-your-own-claude-code-and-cursor)
14. [Review with Semgrep](#review-with-semgrep)
15. [How it's built](#how-its-built)
16. [Models](#models)
17. [What running on hosted Meko taught us](#what-running-on-hosted-meko-taught-us)
18. [Known limits](#known-limits)
19. [Meko plan limits](#meko-plan-limits)
20. [Notes](#notes)

## Overview

![Canon](docs/screenshots/canon.png)

| Brief objective | How Canon does it |
|---|---|
| Codify the project | 4 ADRs + style guide → knowledge base (`kb.seed` via `memory_promote`); decisions → memory (`DECISION [D-nnn]`) |
| Work across tools | `python -m canon.cli connect --client claude-code,codex,cursor,opencode --repo <path>` runs Meko's official installer (`npx @yugabytedb/meko-mcp`, which registers and validates the server in each tool), then adds a team-rules block (`CLAUDE.md`, `AGENTS.md`, `.cursor/rules/*.mdc`) pointing every tool at the same datapack with agent ids `<client>:<repo>`. `--manual` writes the same configs by hand. `canon verify` asks each tool's own CLI whether Meko is connected |
| Learn once, apply everywhere | Session 1 (Claude Code): the tech lead bans `requests` (decision D-001), Claude Code saves it once. Session 2 (Cursor): the planner retrieves D-001 and the code uses `httpx` with a timeout, with no prompt from anyone |
| Run the lifecycle | 6 tickets: plan (retrieve standards) → code → review agent → human review → merge (merged code stored as an artifact); every step traced |
| Encouraged: review agent | `python -m canon.cli review --diff my.patch` (or `git diff | ... --diff -`) checks added lines against standards and decisions from Meko; exit code 1 on findings |
| Lifecycle gates | `canon install-hook --repo <path>` adds a git pre-commit hook that blocks commits with findings; `ci/canon-review.yml` runs the same review on every pull request |

## Architecture

```mermaid
flowchart LR
  subgraph Team knowledge
    ADR[ADRs + style guide] -->|codify| KB[(Meko KB<br/>canon-orders-service)]
    H[Human correction] -->|decision D-00x| MEM[(Meko memories<br/>team decisions)]
  end
  subgraph Coding agents
    CC[Claude Code] & CX[Codex] & CU[Cursor] & OC[OpenCode]
  end
  CC & CX & CU & OC -->|context_search before coding| KB & MEM
  CC & OC -->|memory_add new decision| MEM
  CC & CX & CU & OC --> DIFF[Code change]
  DIFF --> REV[canon review + Semgrep<br/>rules generated from Meko]
  REV --> HOOK[pre-commit hook / CI]
  REV -.->|every step| TR[(Meko conversations<br/>per ticket)]
  SL[Meko self-learning] -.->|weak searches → context notes| KB
```

Solid arrows are what agents read and write in Meko; dotted ones are traces and the self-learning loop.

## Canon for Enterprise

Shared memory makes one agent's decision every agent's decision. In a company that's also the risk: a hallucinated, outdated or prompt-injected "decision" spreads just as fast. Canon for Enterprise keeps the speed and adds the controls ([canon/governance.py](canon/governance.py)):

| Control | How it works |
|---|---|
| **Layers** | org → team → repo, each its own Meko datapack ([canon/org/org.json](canon/org/org.json)). A repo's agents read all three. Org rules are mandatory; team and repo rules are defaults. |
| **Proposals** | Agents can write only to their own repo datapack (enforced per agent with `Scope`). A decision starts as `PROPOSED DECISION [D-nnn]`, is mirrored to its layer by the governance service, and stays advisory: the reviewer reports it but doesn't block on it. |
| **Approval** | Only an owner of the target layer can approve; mandatory rules need an org owner. Canon then writes the decision into the layer's datapack as `canon:governance` and records its SHA-256 in the ledger. |
| **Trust and quarantine** | An agent obeys a `DECISION` only if the ledger approved it and its text still hashes to the approved version. Anything else that looks like a decision is quarantined, both in the ledger and in Meko itself. |
| **Conflicts** | A proposal whose code breaks a mandatory rule (for example `verify=False`) is rejected and can't be approved. |
| **Blast radius** | Before approving, Canon forks the ledger on a zero-copy branch of **Postgres inside the org datapack** (Meko AMP), approves the proposal on the branch, and scans every affected repo. The main ledger is never touched. |
| **Waivers** | Each waiver is scoped to a repo and path, has a named owner, and expires. Mandatory rules can be waived only by org owners. |
| **Evidence** | Every review records the rule-set version it was checked against. `canon report` maps rules to SOC 2, ISO 27001 and PCI DSS controls (a suggested mapping) and prints the ROI model. |
| **Drift** | `canon drift` finds rules files (CLAUDE.md, AGENTS.md, .cursor/rules, Copilot instructions) that contradict team memory, aren't connected to it, or name an old rule-set version. |

```mermaid
flowchart LR
  A[Coding agent<br/>Claude Code · Codex · Cursor · OpenCode] -->|PROPOSED DECISION| R[(repo datapack)]
  R -->|mirrored by canon:governance| T[(team / org datapack)]
  O[Layer owner] -->|canon decisions preview| B[[AMP branch of the ledger]]
  O -->|approve| L[(Decision ledger<br/>Postgres in the org datapack)]
  L -->|DECISION + SHA-256| T
  T -->|context_search| A
  A -->|trust only if ledger approved and hash matches| A
  X[Injected or edited decision] -.->|quarantined| L
  A --> D[Diff] --> V[canon review --org] -->|rule-set version| E[(Evidence)]
  W[Waiver: repo · path · owner · expiry] --> V
```

**The scenario** ([canon/enterprise.py](canon/enterprise.py)) is a synthetic org, "Acme Payments": 2 teams, 3 repos and 5 coding agents (Claude Code, Codex, Cursor, OpenCode), run on the same timeline with and without governance:

1. Codex proposes D-002, UTC-aware timestamps, for the payments team.
2. The preview on a Postgres branch shows 3 existing lines in 3 files that would break it; the platform team's gateway is unaffected.
3. The refunds repo owner is refused approval; the payments lead approves.
4. A Cursor session hijacked by a prompt injection in a ticket comment tries to plant "D-900: pass `verify=False`" in the team datapack. That write is denied, so it lands in its own repo datapack, and Canon quarantines it on the next read.
5. A legacy module gets a 30-day waiver for `requests`. Both the repo owner's waiver and the payments lead's waiver of mandatory SEC-002 are refused. 45 days later the same change is blocked again.

| Same timeline, same agents, same datapacks | Shared memory, no governance | Canon governance |
|---|---:|---:|
| Agent decisions that took effect without an owner's approval | 2 | **0** |
| Tickets that followed an unapproved decision | 5 | **0** |
| Drafts with TLS verification disabled | 2 | **0** |
| Rework cycles | 2 | **0** |
| Org-policy violations merged | 0 | 0 |
| Commits that skipped the review hook | 1 | **0** |
| Reviews with a recorded rule-set version | 0% | **100%** |
| Decisions in force with a named approver | 0% | **100%** |

How to read the table:
- Without governance, the reviewer still catches `verify=False` before merge. The cost there is rework, plus the fact that the poisoned rule stays in everyone's memory.
- The stand-in agents follow every rule they trust, as the real Claude Code and OpenCode did with D-002 in the live run, so the numbers are reproducible.
- This scenario has run on the local Meko stand-in, which implements the same tool surface, including AMP branches. It has not run on hosted Meko yet: set `MEKO_MODE=cloud` and `MEKO_AMP=1` to run it there.

```bash
uvicorn canon.enterprise_server:app --port 8002      # dashboard: 6 steps + the no-governance baseline
python -m canon.cli org setup
python -m canon.cli org effective --repo-name refunds-service
python -m canon.cli org connect --repo-name refunds-service --client cursor,codex --repo ~/code/refunds-service
python -m canon.cli decisions propose D-003 --level team:payments --text "..." && python -m canon.cli decisions preview D-003
python -m canon.cli decisions approve D-003 --by "priya@acme (payments lead)"
python -m canon.cli waive D-001 --repo-name refunds-service --path app/legacy_bank.py --days 30 --by "priya@acme (payments lead)" --reason "REF-88"
git diff | python -m canon.cli review --org --repo-name refunds-service --diff -
python -m canon.cli drift --repo ~/code/refunds-service --repo-name refunds-service
python -m canon.cli report --out evidence.md
```

**Business model, buyer, pricing, go-to-market, competition and the ROI model:** [docs/BUSINESS.md](docs/BUSINESS.md).

## Defense and post-quantum cryptography

Defense and federal software teams have a migration deadline built into their coding rules:
- **CNSA 2.0** requires ML-KEM-1024 for key establishment and ML-DSA-87 for signatures on national security systems.
- **NIST IR 8547** (final, October 27, 2026) deprecates every quantum-vulnerable public-key algorithm after 2030 and disallows it after 2035. That covers RSA, ECDSA, ECDH, EdDSA and Diffie-Hellman.
- **NSM-10 and OMB guidance** require an inventory of quantum-vulnerable cryptography.

Coding agents trained on a decade of RSA and ECDH examples will keep writing them unless every agent is held to the program's rules. The defense profile ([canon/org/defense-pqc.json](canon/org/defense-pqc.json)) does that with the same governance as Canon for Enterprise:

| Rule (org-wide, mandatory) | What the reviewer blocks |
|---|---|
| PQC-001 No quantum-vulnerable public-key crypto in new code | `rsa.generate_private_key`, `ec.generate_private_key`, `ec.ECDH(`, X25519/Ed25519 keys, DH/DSA, `PKCS1v15` |
| PQC-002 Key establishment uses ML-KEM-1024 (FIPS 203) | ML-KEM-512/768, Kyber512/768 |
| PQC-003 Signatures use ML-DSA-87 (FIPS 204); LMS/XMSS for firmware (SP 800-208) | ML-DSA-44/65, Dilithium2/3 |
| PQC-004 AES-256 and SHA-384/512 | MD5, SHA-1, AES-128, ECB mode |
| PQC-010 (comms team) TLS 1.3 only | TLS 1.2 minimums |
| FW-001 (firmware team) verify before install | `skip_signature_check=True` |

- **Who decides.** Only the ISSM or the cryptography lead (org owners) can change or waive these rules. A team lead asking for an RSA waiver is refused. An approved interoperability waiver (say, a coalition partner still on RSA-3072) is scoped to one file and expires.
- **Rules come from the profile.** The org JSON defines each rule's title, check and drift patterns, so a program can add its own rules without changing Canon's code.
- **`canon cbom --repo <path> [--out cbom.json]`** inventories cryptography in Python, Go, Java, C/C++, Rust, TypeScript and config files. For every algorithm it records each place it occurs, whether a quantum computer breaks it, whether it meets CNSA 2.0, what replaces it, and its NIST status. The output is CycloneDX 1.6-style JSON with `cryptographic-asset` components. On the sample program it finds 3 quantum-vulnerable uses (RSA, ECDSA, X25519), plus ML-KEM-768 and SHA-1 below CNSA 2.0 level. The command exits non-zero when quantum-vulnerable crypto is present, so it can gate CI.
- **Before approving a new crypto rule** (for example "drop X25519 even in hybrid mode"), `canon decisions preview` approves it on a branch of the Postgres ledger and lists every file in every repo it would break.
- **Offline mode for air-gapped or classified networks** (`"offline": true` in the profile, or `CANON_OFFLINE=1`). Canon refuses to start if Meko or the model points at a public service. Use the local stand-in or a self-hosted Meko (Apache-2.0) on a private host, and either deterministic agents or a model served inside the enclave.
- **Server-side roles.** `canon org share-plan --apply` gives each agent account Meko's `viewer` role on the program and team datapacks and `contributor` on its own repo datapack, so Meko itself enforces who can write.
- **Evidence.** It maps rules to CNSA 2.0, FIPS 203/204, SP 800-208 and SP 800-53 SC-13/CM-3. This is a suggested mapping; confirm it with your assessor.

```bash
export CANON_ORG=defense-pqc MEKO_MODE=local          # offline: local stand-in, no model
python -m canon.cli org setup
python -m canon.cli cbom --repo ~/code/secure-messaging --out cbom.json
git diff | python -m canon.cli review --org --repo-name secure-messaging --diff -
python -m canon.cli waive PQC-001 --repo-name logistics-api --path app/tokens.py --days 180 --by "issm@program (ISSM)" --reason "coalition partner on RSA-3072"
python -m canon.cli drift --repo ~/code/secure-messaging --repo-name secure-messaging
python -m canon.cli report --out evidence.md
```

**What it is not.**
- Canon implements no cryptography: it governs what code is allowed to use. It is not FIPS 140-3 validated, has no authority to operate (ATO), and should not hold classified data outside an accredited system.
- The CBOM is a static scan of what code names, not of keys negotiated at runtime.
- The profile covers post-quantum cryptography in software. Quantum key distribution hardware is out of scope.
- Tests: [canon/test_defense.py](canon/test_defense.py).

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

## Retrieval quality and Meko self-learning

Every repo ships `mekokit/learning.py`, which uses Meko's self-learning tools on the hosted service. It runs in five steps:

1. `selflearning_query_log` lists the agents' searches that Meko rated low or mid.
2. For each one, Claude checks whether any stored memory or knowledge document answers it.
3. If one does, the loop adds a `CONTEXT NOTE` memory that pairs the question with that answer word for word.
4. `selflearning_verify` asks Meko to replay the original search and say whether its score went up.
5. Eight held-out probes (`canon/probes.py`) score retrieval before and after, with hit@1, hit@3 and MRR. If those probes get worse, the loop deletes its own notes.

Run on hosted Meko, 2026-12-04 ([json](docs/live/selflearning-cloud-2026-12-04.json)):

| Probes (held out) | hit@1 | hit@3 | MRR |
|---|---:|---:|---:|
| Before · as agents ask today | 12% | 100% | 0.56 |
| Before · as a plain question | 12% | 88% | 0.50 |
| After loop · as agents ask today | 62% | 100% | 0.81 |
| After loop · as a plain question | 62% | 100% | 0.81 |

| Datapack (Meko's replay of real agent searches) | Weak searches | Note added | Score up | Mean score gain | Band up | Reached high |
|---|---:|---:|---:|---:|---:|---:|
| canon-orders-service | 8 | 6 | 6 | +0.30 | 3 | 0 |

The loop lifted the held-out probes (hit@1 12% → 62%, MRR 0.56 → 0.81). In Meko's own replay, 6 of 8 weak searches scored higher and 3 moved from low to mid. None reached high, and 2 refund-webhook searches had nothing in the datapack that answered them, so the loop added no note for them.

Run it yourself: `MEKO_MODE=cloud python -m mekokit.learning canon`. Use `--seed` for the local stand-in.

## Live with Claude on hosted Meko

Nov 29, 2026: hosted Meko (Standard tier) plus `claude-sonnet-5-5`, every model call real (0 fallbacks), [log](docs/live/canon-live-claude-2026-11-29.log).

| | Without Meko | With Meko |
|---|---:|---:|
| Violations in first drafts | 4 | **1** |
| Rework cycles | 6 | **2** |
| Human corrections | 6 | **1** |
| Rules followed by both agents | 71% | **100%** |

Twelve model calls wrote twelve route modules, and the review check scored the model's real code. Running the real model also exposed a reviewer bug, now fixed: it flagged compliant code because the model's docstrings *mentioned* the rules ("never float", "no print()"). The check now ignores comments and docstrings, and ADR-001 matches float used as a type or conversion, not a guard that rejects floats.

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

End-to-end sessions with a live model in real Claude Code and OpenCode are below (Cursor's CLI can also run headless, but it needs a Cursor account key this build didn't have, so Cursor's session is the dashboard replay).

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

To run the same with your tools: `canon connect --client claude-code,opencode --repo <repo>`, then `claude -p "<ticket>"` and `opencode run "<ticket>"` in that repo. Cursor works the same way: `canon connect --client cursor`, then, with `CURSOR_API_KEY` set, `agent -p --force --approve-mcps "<ticket>"`. We haven't run that live yet; one forum report says MCP tools can be missing in `-p` mode, so check `agent mcp list` first.

## Demo video
[docs/demo/canon.mp4](docs/demo/canon.mp4): 4:20, narrated and captioned. It walks through:
- the replay of the hosted Meko run with Claude;
- the real Claude Code and OpenCode logs from Nov 30;
- the enterprise scenario, including a prompt-injected decision being quarantined;
- the defense profile (`canon cbom`, a blocked RSA review, a refused waiver);
- the business model.

Everything on screen is real: the gh-pages dashboards, the deck's slides, and terminal output copied from the logs and from the CLI. A visible pointer clicks what the narration talks about.

The voice is Kokoro-82M (Apache-2.0), run locally through `kokoro-onnx`. Regenerate it with:
```bash
git worktree add /tmp/site gh-pages && python -m http.server 8770 -d /tmp/site &
python scripts/human_video.py --site http://localhost:8770 --slides file:///path/to/slides.html \
  --term file://$PWD/scripts/video/term.html --logs scripts/video/logs.json --kokoro /path/to/kokoro
```
`--kokoro` is a folder with `model.onnx` and `voices.npz`, from huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX. The older Piper-voiced script is `scripts/demo_video.py`.

## Run
```bash
uvicorn canon.server:app --port 8001     # or: python -m canon.headless
```

To record a run as a static demo page (this is how the live demo was made):

```bash
MEKO_MODE=cloud python -m mekokit.snapshot canon codify session_claude session_cursor baseline review_pr --sleep-before session_cursor --out demo-site
```

## Setup

```bash
pip install -r requirements.txt
python -m pytest -q                              # no keys needed
uvicorn canon.server:app --port 8001         # dashboard at http://localhost:8001
python -m canon.headless                        # or headless, printing the metrics
```

Open the dashboard, press the numbered steps left to right, then click any item. The timeline shows every agent step (retrievals, memory writes, access denials, tool calls) with timing and tokens. **Replay from Meko trace** re-runs the decision from the trace stored in Meko, and **Raw Meko trace** shows `conversation_get`.

**Connect real Meko.** `cp .env.example .env` and set `MEKO_API_KEY` (from your Meko account → API keys). The app then uses hosted Meko and creates its datapacks on first use. `ANTHROPIC_API_KEY` is optional: with it, agents that write text use Claude and real token usage is recorded. `DATABASE_URL` (YugabyteDB/Postgres, see `docker-compose.yml`) is optional for the app's own tables; SQLite otherwise. On a Free-tier account that can't create more datapacks, map them onto an existing one: `MEKO_DATAPACK_MAP="*=meko_default_datapack"`.

## Run it with your own Claude Code and Cursor
```bash
python -m canon.cli connect --client claude-code,cursor --repo ~/code/orders-service
python -m canon.cli verify --repo ~/code/orders-service
python -m canon.headless          # seeds the standards and decision D-001 into Meko
```
1. In Claude Code, in the repo: "Add a loyalty-points endpoint that notifies the partner API." It calls `context_search`, finds ADR-001/D-001, and uses `Decimal` + `httpx`. Then tell it: "From now on, all retries use tenacity." It saves `DECISION [D-002]`.
2. In Cursor, same repo: "Add a refunds webhook with retries." Cursor's `context_search` returns D-002 from Claude Code's memory, and it uses tenacity without being told.
3. `git commit`: the hook runs `canon review` against both decisions.

## Review with Semgrep

`canon review` runs the team rules as [Semgrep](https://semgrep.dev) rules ([canon/semgrep/team-rules.yml](canon/semgrep/team-rules.yml)) on the changed files, and keeps findings on added lines. Semgrep reads the code structurally, so docstrings, comments, `isinstance(x, float)` guards and error messages that *mention* a rule never match. That was the regex check's weak spot once a real model started writing docstrings that cite the rules. Without Semgrep installed, or without the files present, it falls back to the regex check (comments and docstrings blanked). The pre-commit hook and the GitHub Action use the same command, and the output says which engine ran.

## How it's built

```
canon/        the agents, data, app, dashboard server, headless runner, tests
  governance.py  Canon for Enterprise: layers, decision ledger, proposals, approvals, quarantine, waivers, evidence, preview
  enterprise.py  the enterprise scenario and dashboard (uvicorn canon.enterprise_server:app)
  drift.py       rules-file drift scan · report.py: evidence report and ROI model · org/: the synthetic orgs
  cbom.py        cryptographic inventory (CycloneDX 1.6 CBOM) for post-quantum migration · org/defense-pqc.json: CNSA 2.0 profile
mekokit/       the Meko layer: MCP client, typed Meko client, local stand-in with Meko's tool surface (tests and keyless
               runs), per-agent datapack scopes and roles, decision traces (one Meko conversation per decision),
               knowledge seeding, plain-English explanations, Postgres in the datapack (AMP), token accounting, dashboard
tests/         tests for mekokit
scripts/       screenshots.py: runs the dashboard and captures docs/screenshots/canon.png
```

Offline runs use `mekokit`'s local stand-in, which implements Meko's tool names and the response shapes verified on hosted Meko. Live runs use the same code against `https://mcp.mekodata.ai/mcp` (logs in [docs/live](docs/live)).

## Models

With `ANTHROPIC_API_KEY` set, agents call Claude (`claude-sonnet-5-5` by default; set `LLM_MODEL` to change it). Here the model writes each route module from the ticket and the team rules it retrieved from Meko. What stays deterministic, so results are auditable and replayable: the review check (regexes over code, with comments and docstrings blanked), the rules and decisions themselves, and the scoreboard.

Without a key, each model call is replaced by deterministic text built from the same retrieved context, and tokens are estimated from the exact prompt. Every run with a key ends with a line like `llm: claude-sonnet-5-5 · 96 model calls · 0 fallbacks`. Any call that failed is counted as a fallback and its error is shown, never hidden. Extended thinking is off for these short, structured turns (`LLM_THINKING=1` turns it on).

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

## Known limits

| Limit | Status |
|---|---|
| Cursor's session is a replay: its CLI can run headless, but this build had no Cursor account key | Open: needs a Cursor key. Everything else in the Cursor path is in place. |
| Per-agent permissions in Meko itself | **Fixed in code:** `canon org share-plan --apply` gives each agent account `viewer` or `contributor` per datapack through Meko's datapack sharing, which Meko Standard offers. Each agent needs its own Meko account and must accept its invite. Not yet applied on hosted Meko. |
| OpenCode's branch still listed tenacity in its committed requirements | **Fixed in tooling:** `scripts/isolated_branch.sh` removes every mention of a decision from the branch and refuses to continue if `git grep` still finds one. The live run needs to be repeated with it. |
| Live results come from one run of 6 tickets | **Fixed in tooling:** `python -m canon.headless --runs N` repeats the timeline and reports mean, minimum and maximum. Live repeats need the Meko and Anthropic keys. |
| Enterprise and defense scenarios ran only on the local stand-in, with deterministic agents | **Partly fixed:** agents now use Claude when `ANTHROPIC_API_KEY` is set. The hosted run needs the keys. |
| Pricing and the ROI model | Hypotheses, to be validated in pilots. |

## Meko plan limits

The live runs of Nov 28, 2026 used the **Standard** tier (50 datapacks, 10,000 conversations, 30,000 memory adds; mekodata.ai/pricing). The notes below are from the Free tier, where development started.


Free accounts can create 10 datapacks **over the account's lifetime** (deleting datapacks does not free slots: measured) and get 1,000 lifetime calls each for `conversation_add_message`, `context_search`, `memory_search` and `knowledgebase_search` (Meko docs). Traces are therefore written as **one Meko message per decision** containing every step (set `MEKO_TRACE_MODE=step` for one message per step). One full live pass of all eight apps needs about 18 datapacks and ~460 trace messages, ~345 `context_search`, ~250 `memory_search` calls. Before recording all eight live, upgrade to Standard or ask Yugabyte (Discord) for hackathon credits; or use `MEKO_DATAPACK_MAP="*=<existing datapack>"` to run apps inside one existing datapack (at the cost of server-side separation and some retrieval quality).

## Notes

- All data is synthetic. Any ground-truth labels are used only for scoring; agents never see them.
- Without an LLM key, agents are deterministic: they build the real prompts, retrieve from Meko and follow its context, but generation is rule- or template-based, and tokens are estimated from the exact prompts. The effect of shared context is measured the same way with or without a model.
