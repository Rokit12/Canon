# Canon · ContextCon submission

**Theme:** Theme 1 · Coding agents and ADLC
**One line:** Teach the standard once: every coding agent (Claude Code, Codex, Cursor, OpenCode) reads and writes the same team memory in Meko.
**Repository:** https://github.com/Rokit12/Canon
**Live demo:** https://rokit12.github.io/Canon/ (recorded run on hosted Meko with Claude; click the steps to replay it)
**Enterprise demo:** https://rokit12.github.io/Canon/enterprise/ (governance scenario, recorded on the local Meko stand-in)
**Business case:** [docs/BUSINESS.md](docs/BUSINESS.md)
**Demo video:** [docs/demo/canon.mp4](https://github.com/Rokit12/Canon/blob/main/docs/demo/canon.mp4) (4:20; hosted-Meko replay, the real agent logs, enterprise governance with a blocked prompt injection, the defense profile, the business model)
**Pitch deck:** [docs/Canon-pitch-deck.pdf](https://github.com/Rokit12/Canon/blob/main/docs/Canon-pitch-deck.pdf), 18 slides, including Canon for Enterprise, the business model and the defense profile

## Problem
Each coding tool keeps its own rules file. Decisions made in one session never reach the next tool, so humans repeat the same corrections.

## Solution
ADRs and the style guide go into a Meko datapack. `canon connect` runs Meko's official installer for each tool and adds a rules block pointing at that datapack. A decision made in any session is saved once as a team memory, and the next agent finds it with `context_search`. `canon review` checks every diff against the same memory, with generated Semgrep rules, as a pre-commit hook or in CI.

## Canon for Enterprise
Shared memory makes one agent's decision every agent's decision; in a company a hallucinated or prompt-injected "decision" spreads just as fast. Canon for Enterprise adds:
- **Layers:** org → team → repo, each its own Meko datapack.
- **Approval:** agents can only propose; owners approve.
- **Trust:** agents obey a decision only if the ledger approved it and its text still hashes to the approved version.
- **Quarantine:** unapproved or changed decision memories are flagged in the ledger and in Meko.
- **Blast-radius preview:** before approving, Canon runs a preview on a Postgres branch inside the org datapack (Meko AMP).
- **Waivers and evidence:** waivers expire, and every review records the rule-set version it was checked against.
- **Controls:** rules are mapped to SOC 2, ISO 27001 and PCI DSS controls.

The same timeline was run with and without governance: 2 teams, 3 repos, 5 agents, and a prompt-injected "verify=False" decision.

| | No governance | With Canon governance |
|---|---|---|
| Unapproved decisions that took effect | 2 | 0 |
| Drafts with TLS disabled | 2 | 0 |
| Hook bypasses | 1 | 0 |
| Reviews with a recorded rule-set version | 0% | 100% |

## Business model
- **Buyer:** VP Engineering / Head of Platform, with AppSec as co-signer. First segment: regulated teams (fintech, payments, health) with 100–2,000 engineers that use several AI coding tools.
- **Pricing (hypothesis):** Community free (Apache-2.0); Team $12 per developer per month; Enterprise $19 per developer per month, minimum 100 seats; Meko billed to the customer's own account.
- **Go to market:** free CLI, then a 4-week pilot (drift scan → import rules → measure → evidence report), expansion team by team, and co-selling with Yugabyte/Meko.
- **ROI model:** measured 6 → 1 human corrections and 6 → 2 rework cycles. With stated assumptions for 200 developers, that's about 14,000 engineer hours a year, or 14.8× cost; 3.7× at a quarter of the measured effect.

## Defense and post-quantum cryptography
The defense profile (`CANON_ORG=defense-pqc`) turns CNSA 2.0 and NIST's post-quantum standards (FIPS 203/204, NIST IR 8547: RSA/ECC deprecated after 2030, disallowed after 2035) into mandatory org rules for every coding agent:
- **Rules:** ML-KEM-1024, ML-DSA-87, LMS/XMSS for firmware, AES-256 and SHA-384/512.
- **Waivers:** only the ISSM can waive these rules, and waivers expire.
- **Inventory:** `canon cbom` writes a CycloneDX 1.6 cryptographic inventory of quantum-vulnerable crypto, as NSM-10 asks for.
- **Offline mode:** for air-gapped networks, Canon refuses public Meko or model endpoints.
- **Server-side roles:** Meko roles per agent account.

Canon implements no cryptography and isn't FIPS 140-3 validated; it governs what code may use.

## How it uses Meko
knowledge base (`memory_promote`), memories for decisions, `context_search` from inside the coding tools, conversations per ticket, artifacts for merged code, official `meko-mcp` installer. Enterprise:
- one datapack per org, team and repo layer, with each agent scoped to read all three and write only its own;
- `memory_update` to retire approved proposals and to quarantine poisoned memories;
- the decision ledger in AMP Postgres inside the org datapack, with zero-copy branches for blast-radius previews;
- the evidence report stored as a Meko artifact.

## Third-party tools
Semgrep (team rules generated from ADRs), Claude Code 2.1 and OpenCode 1.18 driven headless, git hooks, GitHub Actions; Anthropic Claude (`claude-sonnet-5-5`), FastAPI dashboard, CycloneDX 1.6 (CBOM format); Playwright, Kokoro-82M TTS (local, Apache-2.0) and ffmpeg for the demo video.

## Results
- Live with Claude on hosted Meko, two runs (same 6 tickets, each tool's own rules file → Canon):

  | | Nov 29 | Dec 11 (the run in the live demo and video) |
  |---|---|---|
  | Violations in first drafts | 4 → 1 | 3 → 1 |
  | Human corrections | 6 → 1 | 5 → 1 |
  | Rework cycles | 6 → 2 | 5 → 2 |
  | Rules followed by both agents | 71% → 100% | 86% → 100% |
- Meko self-learning loop on hosted Meko: held-out probes ranked first 12% → 62% (MRR 0.56 → 0.81)
- Real Claude Code saved decision D-002 to Meko; real OpenCode, on another branch, retrieved it and applied it (transcripts in docs/live)
- Meko's installer on 4 clients: connectivity, all 57 tools and a canary search ✓ for each (Claude Code's config check failed, but `canon verify` shows it connected)
- Pre-commit hook blocked a commit with float money, `print()` and `requests` (4 findings)

Logs for every live run are in `docs/live/`. The dashboard and tests also run fully offline on a local Meko stand-in.

## Run it
```bash
pip install -r requirements.txt && cp .env.example .env   # add MEKO_API_KEY, ANTHROPIC_API_KEY
uvicorn canon.server:app --port 8000                      # or: python -m canon.headless
```

## Known limits
- Cursor's session is a replay: its CLI can run headless, but this build had no Cursor account key.
- Per-agent Meko permissions are now generated and applied with `canon org share-plan --apply`, using viewer and contributor roles through Meko datapack sharing. They have not been applied on hosted Meko yet, and each agent needs its own Meko account.
- OpenCode's branch still listed tenacity in its committed files. `scripts/isolated_branch.sh` now guarantees a clean branch, and the live run is to be repeated with it.
- Live results come from two runs of 6 tickets. `python -m canon.headless --runs N` now reports mean and range; more live repeats are pending.
- The enterprise and defense scenarios have run on the local Meko stand-in. Their agents use Claude when a key is set; the hosted run is pending.
- Pricing and the ROI model are hypotheses to validate in pilots.
