# Canon · ContextCon submission

**Theme:** Theme 1 · Coding agents and ADLC
**One line:** Teach the standard once: every coding agent (Claude Code, Codex, Cursor, OpenCode) reads and writes the same team memory in Meko.
**Repository:** https://github.com/Rokit12/Canon
**Live demo:** https://rokit12.github.io/Canon/ (recorded run on hosted Meko with Claude; click the steps to replay it)
**Demo video:** [docs/demo/canon.mp4](docs/demo/canon.mp4) (3:32)
**Pitch deck:** 12 slides (PDF uploaded with the submission)

## Problem
Each coding tool keeps its own rules file. Decisions made in one session never reach the next tool, so humans repeat the same corrections.

## Solution
ADRs and the style guide go into a Meko datapack. `canon connect` runs Meko's official installer for each tool and adds a rules block pointing at that datapack. A decision made in any session is saved once as a team memory, and the next agent finds it with `context_search`. `canon review` checks every diff against the same memory, with generated Semgrep rules, as a pre-commit hook or in CI.

## How it uses Meko
knowledge base (`memory_promote`), memories for decisions, `context_search` from inside the coding tools, conversations per ticket, artifacts for merged code, official `meko-mcp` installer.

## Third-party tools
Semgrep (team rules generated from ADRs), Claude Code 2.1 and OpenCode 1.18 driven headless, git hooks, GitHub Actions; Anthropic Claude (`claude-sonnet-5-5`), FastAPI dashboard, Playwright, Piper TTS + ffmpeg (demo video).

## Results
- Live with Claude: violations in first drafts 4 → 1; human corrections 6 → 1; rework cycles 6 → 2; rules followed by both agents 71% → 100%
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
- Per-agent permissions inside Meko need the Pro tier; on Standard, separation is per datapack.
- OpenCode's branch already had tenacity in its committed files, so D-002 may not have been its only clue.
- Live results come from one run of 6 tickets.
