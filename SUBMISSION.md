# Canon · ContextCon submission

The form, field by field.

| Field | Value |
|---|---|
| **Title** | Canon (Theme 1): Decide once, every coding agent remembers |
| **Theme** | Challenge 1: One Memory, Every Coding Agent |
| **Video URL** | 4:20 demo, the YouTube upload of [docs/demo/canon.mp4](docs/demo/canon.mp4) |
| **Presentation** | [docs/Canon-pitch-deck.pdf](docs/Canon-pitch-deck.pdf) (18 slides) |
| **Demo link** | https://rokit12.github.io/Canon/ (enterprise scenario: https://rokit12.github.io/Canon/enterprise/) |
| **Repository** | https://github.com/Rokit12/Canon |
| **Source code** | canon-source.zip (`git archive` of `main`, without the video) |
| **Additional file** | canon-extras.zip: business plan, sample evidence report, sample CBOM, this file |

## Description

**Decide once. Every coding agent remembers.**

Teams now run Claude Code, Cursor, Codex and OpenCode side by side. Each reads its own rules file, the files drift apart, and a decision made in one session never reaches the next tool. So humans make the same correction again, in every tool.

**Canon turns Meko into one shared, governed memory for all of them.**
- **Codify:** ADRs and the style guide go into a Meko knowledge base; every team decision becomes a memory.
- **Connect:** `canon connect` wires every coding tool to the same datapack, using Meko's official installer.
- **Learn once:** one agent saves a decision, and the next one finds it with `context_search` before writing a line.
- **Enforce:** `canon review` checks every change against that memory, in the pre-commit hook and in CI.

**Proven live on hosted Meko with Claude**
- **First-draft violations 3 → 1, human corrections 5 → 1, rules followed by both agents 86% → 100%.** Same 6 tickets, each tool's own rules file vs Canon. This is the Dec 11 run, shown in the live demo and the video; the Nov 29 run gave 4 → 1, 6 → 1 and 71% → 100%.
- **Real tools, not a simulation:** real Claude Code saved a team decision. Real OpenCode, on a separate branch, found it in Meko and applied it without being told. Transcripts are in [docs/live](docs/live).
- **It improves itself:** Meko's self-learning loop raised how often the right answer comes first from 12% to 62%.

**Safe for a company: agents propose, owners approve**

A shared memory spreads a bad or injected decision as fast as a good one. Canon closes that hole:
- **Agents trust only owner-approved decisions** whose text still matches the approved version. Anything else is quarantined.
- **Each rule is previewed on a Postgres branch inside Meko before approval**, listing every file it would break.
- **Exceptions expire, and every review records the exact rule set it was checked against.** That's audit evidence mapped to SOC 2, ISO 27001 and PCI DSS.
- **The test:** with a prompt-injected "turn off TLS" decision planted, 0 unapproved decisions took effect (vs 2 without governance) and 0 drafts disabled TLS (vs 2). This was run on the local Meko stand-in.

**Ready for defense's post-quantum deadline**

NIST deprecates RSA and ECC after 2030. Canon's defense profile makes NSA's CNSA 2.0 (ML-KEM-1024, ML-DSA-87) a rule for every agent. It blocks new RSA code at review, inventories quantum-vulnerable crypto as a CycloneDX CBOM, and runs offline for air-gapped networks.

**A business, not just a demo**
- **Pricing:** free open-source CLI; Team at $12 and Enterprise at $19 per developer per month.
- **Buyers:** regulated engineering teams, with AppSec as co-signer.
- **Rollout:** a 4-week pilot measured by Canon's own scoreboard.
- **ROI model:** 14.8× for 200 developers, and 3.7× even at a quarter of the measured effect. See [docs/BUSINESS.md](docs/BUSINESS.md).

**Every part of Meko**
- **Conversations:** decision traces.
- **Memory:** decisions and proposals.
- **Learning:** the self-learning loop.
- **Knowledge:** ADRs and policies, one knowledge base per layer.
- **Artifacts:** merged code and audit reports.
- **Decision tracing:** replay from the Meko trace.
- **Postgres inside the context:** the governance ledger plus preview branches.
- **Sharing context:** org, team and repo datapacks, with roles per agent.

**Try it:** live demo rokit12.github.io/Canon · enterprise demo rokit12.github.io/Canon/enterprise · code github.com/Rokit12/Canon

## Instructions to Run

Every part can be tested offline with no keys, in about 6 minutes.

**1. Install and test (1 min, no keys)**
1. Unzip the source, or run `git clone https://github.com/Rokit12/Canon && cd Canon`
2. `pip install -r requirements.txt`
3. `MEKO_MODE=local python -m pytest -q`: 40 tests pass and 1 is skipped. They run on Meko's local stand-in.

**2. Core demo: one memory, every agent (2 min)**
1. `MEKO_MODE=local uvicorn canon.server:app --port 8001`, then open http://localhost:8001
2. Press steps 1 to 5 from left to right. Claude Code makes decision D-001, Cursor follows it from Meko, and the scoreboard compares the run with each tool's own rules file.
3. Click any ticket, then **Replay from Meko trace**.

**3. Enterprise governance (2 min)**
1. `MEKO_MODE=local uvicorn canon.enterprise_server:app --port 8002`, then open http://localhost:8002
2. Press steps 1 to 7. You'll see an agent propose a rule, a preview on a Postgres branch, the refunds owner refused approval, the poisoned "verify=False" decision quarantined, an expiring waiver, the evidence report, and the same timeline without governance.

**4. Defense and post-quantum (1 min)**
```bash
export CANON_ORG=defense-pqc MEKO_MODE=local
python -m canon.cli org setup
python -m canon.cli cbom --repo canon/org/repos-defense
python -m canon.cli waive PQC-001 --repo-name secure-messaging --by "comms-lead@program (comms lead)" --reason test
```
The `cbom` command lists the quantum-vulnerable crypto, and the waiver request is refused, because only the ISSM can waive CNSA 2.0 rules.

**5. Live on hosted Meko with Claude (optional)**
`cp .env.example .env`, add `MEKO_API_KEY` and `ANTHROPIC_API_KEY`, then run `python -m canon.headless --runs 3` to get the average and range over 3 runs.

**No install?** Live demos: rokit12.github.io/Canon and rokit12.github.io/Canon/enterprise

## Third-party tools
- **Semgrep:** team rules generated from the ADRs.
- **Coding agents:** Claude Code 2.1 and OpenCode 1.18, driven headless.
- **Model:** Anthropic Claude (`claude-sonnet-5-5`).
- **Plumbing:** git hooks, GitHub Actions and a FastAPI dashboard.
- **Formats:** CycloneDX 1.6 for the crypto inventory (CBOM).
- **Demo video:** Playwright, Kokoro-82M text-to-speech (run locally, Apache-2.0) and ffmpeg.

## Known limits
- **Cursor:** its session is a replay. Its CLI can run headless, but this build had no Cursor account key.
- **Per-agent Meko permissions:** `canon org share-plan --apply` generates and applies them, using viewer and contributor roles through Meko datapack sharing. They have not been applied on hosted Meko yet, and each agent needs its own Meko account.
- **OpenCode's branch:** it still listed tenacity in its committed files. `scripts/isolated_branch.sh` now guarantees a clean branch, and the live run is to be repeated with it.
- **Live results:** two runs of 6 tickets so far. `python -m canon.headless --runs N` now reports the average and range; more live repeats are pending.
- **Enterprise and defense scenarios:** they have run on the local Meko stand-in. Their agents use Claude when a key is set; the hosted run is pending.
- **Pricing and ROI model:** hypotheses to validate in pilots.
