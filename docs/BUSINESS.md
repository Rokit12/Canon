# Canon for Enterprise: the business case

**One line:** Canon is the governed memory layer for every AI coding agent in a company. Agents propose, owners approve, and every merged change carries evidence of the rules it was checked against, whichever tool wrote it.

## 1. The problem, in a company

- **Agents are now the default way code gets written.** In JetBrains' 2026 Developer Ecosystem Survey (15,000+ developers, May–July 2026), 90% of professional developers used AI coding agents at work at least weekly and 68% daily ([JetBrains](https://blog.jetbrains.com/research/2026/08/ai-coding-agent-adoption-2026/)).
- **Every engineer uses several.** 70% of engineers surveyed by The Pragmatic Engineer use two to four AI tools at once, and 15% use five or more ([Pragmatic Engineer](https://newsletter.pragmaticengineer.com/i/189777574/1-interesting-findings)). Sonar calls the result a fragmented governance challenge that tool-provisioning policies alone can't solve ([Sonar](https://www.sonarsource.com/fr/blog/shadow-ai-is-already-writing-your-code)).
- **Every vendor keeps its own rule store, and none of them is shared.**
  - Copilot's organization instructions apply to Copilot Chat, code review and the cloud agent on github.com ([GitHub changelog](https://github.blog/changelog/2026-04-02-copilot-organization-custom-instructions-are-generally-available/)).
  - Cursor's team rules live on Cursor's servers ([Cursor docs](https://cursor.com/docs/rules)).
  - Claude Code's policy comes from managed settings ([Claude Code docs](https://code.claude.com/docs/en/admin-setup)).
  - AGENTS.md is a portable, vendor-neutral file ([Linux Foundation](https://www.linuxfoundation.org/press/linux-foundation-announces-the-formation-of-the-Agentic-ai-Foundation)), but it is static text per repo. It has no approvals, no expiry and no record of what was enforced.
- **Shared memory is also an attack surface.**
  - Cisco showed that a poisoned memory file makes Claude Code give insecure guidance across sessions ([Cisco](https://blogs.cisco.com/ai/identifying-and-remediating-a-persistent-memory-compromise-in-claude-code)).
  - Academic work describes how a single adversarial memory write can steer an agent long-term ([arXiv 2606.04329](https://arxiv.org/pdf/2606.04329)).
  - The faster a team's memory spreads a decision, the faster it spreads a bad one.

What this costs a company:

1. The same corrections are made again in every tool.
2. Standards drift between CLAUDE.md, AGENTS.md and .cursor/rules.
3. A hallucinated or injected "decision" can reach every agent.
4. When an auditor asks "which rules was this change checked against, and who approved them?", there is no answer.

## 2. Product

| | Canon Community (open source) | Canon Team | Canon Enterprise |
|---|---|---|---|
| Shared memory for Claude Code, Codex, Cursor, OpenCode (`canon connect`, Meko's official installer) | ✓ | ✓ | ✓ |
| `canon review`, pre-commit hook, CI check, Semgrep rules | ✓ | ✓ | ✓ |
| Repos | 1 | unlimited | unlimited |
| Proposals → owner approval; advisory until approved | | ✓ | ✓ |
| Drift scan of every rules file (`canon drift`) | | ✓ | ✓ |
| Org → team → repo layers, mandatory org policies | | | ✓ |
| Decision ledger with hash-verified trust; quarantine of unapproved or changed decisions | | | ✓ |
| Time-boxed, path-scoped waivers with owners | | | ✓ |
| Blast-radius preview on a Postgres branch before approving | | | ✓ |
| Evidence report: rule-set version per review, approvers, control mapping (SOC 2, ISO 27001, PCI DSS) | | | ✓ |
| SSO, single-tenant or BYOC | | | via Meko Pro / Enterprise |

Everything in the Enterprise column is implemented and tested in this repo (`canon/governance.py`, `canon/enterprise.py`, `canon/drift.py`, `canon/report.py`, 13 tests).

## 3. Who buys, who uses

- **Economic buyer:** VP Engineering or Head of Platform / Developer Experience. They own the AI coding budget and the standards.
- **Co-signer:** AppSec / CISO. Poisoned memory and "agents disabled TLS" are their problem; the evidence report is what their auditors ask for.
- **Approvers:** tech leads and code owners. They approve decisions and waivers from the CLI today; a GitHub App and Slack come later.
- **Users:** developers. They don't change tools; their agents read the team's memory through MCP.
- **First segment:** regulated software teams (fintech, payments, health, insurance) with 100–2,000 engineers, more than one AI coding tool in use, and SOC 2, ISO 27001 or PCI DSS audits. These teams need the evidence, so they feel the pain first.

### Second segment: defense and federal post-quantum migration

- **The deadline.**
  - CNSA 2.0 requires ML-KEM-1024 and ML-DSA-87 on national security systems ([NSA CNSA 2.0 FAQ](https://media.defense.gov/2022/Sep/07/2003071836/-1/-1/1/CSI_CNSA_2.0_FAQ_.PDF)).
  - NIST IR 8547, final since October 27, 2026, deprecates every quantum-vulnerable public-key algorithm after 2030 and disallows it after 2035 ([CSA research note](https://labs.cloudsecurityalliance.org/research/csa-research-note-nist-ir8547-pqc-transition-20261030-csa-st/)).
  - Agencies must keep an inventory of quantum-vulnerable cryptography ([6 U.S.C. 1526](https://www.law.cornell.edu/uscode/text/6/1526)).
- **Why it's a fit for Canon.** Every coding agent has to stop writing RSA and ECDH at the same time, a few named people (the ISSM and the cryptography lead) must own every exception, and the evidence has to survive an assessment.
- **What Canon brings:**
  - the `defense-pqc` profile, with mandatory CNSA 2.0 rules;
  - `canon cbom`, a CycloneDX cryptographic inventory;
  - waivers only the ISSM can grant, each with an expiry;
  - an offline mode that refuses public endpoints, so it runs with self-hosted Meko and a model served inside the enclave;
  - evidence mapped to SP 800-53 SC-13 and CM-3.
- **Buyers:** defense primes and federal integrators, sold per program.
- **Pricing:** Enterprise pricing plus a per-program on-prem license (hypothesis).
- **What has to come first:** Canon is not FIPS 140-3 validated. It implements no cryptography; it governs what code may use. Selling into classified programs needs the customer's accreditation path, so the first pilots are unclassified programs and contractors preparing for CNSA 2.0.

## 4. Pricing (hypothesis to validate in pilots)

- **Community:** free, Apache-2.0.
- **Team:** $12 per developer per month.
- **Enterprise:** $19 per developer per month, minimum 100 seats, annual.
- **Meko:** the customer's own Meko account (Meko Pro starts at $4,096/month on an annual commit; self-hosted Meko is free under Apache-2.0, [Meko pricing](https://mekodata.ai/pricing)), or resold.
- **Anchor:** AI code review tools charge per seat at a similar or higher level. CodeRabbit is $24–$72 per developer per month on annual billing ([CodeRabbit FAQ](https://www.coderabbit.ai/FAQ), [analysis](https://www.augmentcode.com/guides/coderabbit-pricing-costs-limits)). Canon sits next to them as the source of the rules they and the coding agents follow.

**Unit economics.** Canon's own infrastructure is a CLI, a small ledger and a dashboard, so the license is close to all margin. The real cost is Meko, which the customer pays for directly:

| Engineers | Meko Pro per developer per month |
|---|---|
| 200 | about $20 |
| 1,000 | about $4 |

## 5. ROI (model, built from measured inputs)

`canon report` prints this model, with every assumption shown.

- **Measured inputs:** Canon's live run with Claude on hosted Meko, Nov 29, 2026, 6 tickets. Human corrections fell from 6 to 1 and rework cycles from 6 to 2.
- **Assumptions:**
  - 200 developers, each with 5 agent tickets a week, 46 working weeks a year.
  - 10 minutes per correction and 15 minutes per rework cycle.
  - Engineer time costs $100 an hour.
  - Canon costs $19 per developer per month, and Meko costs $4,096 a month.

| | Result |
|---|---|
| Time saved | 18.3 minutes per ticket; 46,000 tickets a year; about **14,000 engineer hours** |
| Value | about **$1.4M a year** |
| Cost | $94,752 a year → **14.8×** |
| Effect at a quarter of measured | $351k → 3.7× |

The measured effect comes from 6 synthetic tickets. The model is a way to size a pilot, not a forecast. The pilot below measures the real effect.

The model doesn't count avoided incidents: an injected "verify=False" that reached production, or a failed audit finding.

## 6. Go to market

1. **Bottom-up, open source:** the Community CLI is free. A tech lead connects two agents to one datapack in a few minutes, and `canon review` blocks repeat mistakes on day one.
2. **Land with a 4-week pilot** in one platform or payments team (3 repos, 2 or more agents):
   - **Week 0:** run `canon drift` on every repo. It lists where today's rules files contradict each other, which is usually enough to start the conversation.
   - **Week 1:** import ADRs, style guides and the decisions found in rules files as approved rules.
   - **Weeks 2–3:** measure with Canon's own scoreboard: violations in first drafts, human corrections, rework and repeated corrections.
   - **Week 4:** read out from `canon report`.
   - **Success:** at least 50% fewer repeated corrections, zero unapproved decisions in force, and every merge carrying a rule-set version.
3. **Expand** team by team. Org-wide mandatory policies bring in AppSec, which turns a team tool into a platform purchase.
4. **Channel:** Canon is built on Meko. A listing and co-sell with Yugabyte puts Canon in front of Meko's enterprise customers, and every Canon seat drives Meko usage.

## 7. Competition

| | Shared across agent vendors | Learns decisions from live sessions | Owner approval before agents obey | Protects against poisoned memory | Per-review evidence and waivers |
|---|---|---|---|---|---|
| Copilot organization instructions | Copilot only | no | admins edit text | — | — |
| Cursor team rules | Cursor only | no | admins; can enforce | — | — |
| Claude Code managed settings | Claude Code only | no | admins deploy | — | — |
| AGENTS.md | ✓ (file format) | no | via PR review | — | — |
| Packmind (open source) | ✓ (generates each tool's files) | captures from docs and reviews | yes, governance focus | not its focus | partly |
| AI code review (CodeRabbit "learnings") | its own reviews | from PR feedback | editable | — | — |
| **Canon** | ✓ (live MCP memory in Meko) | ✓ (`PROPOSED DECISION` from any agent) | ✓ ledger, layer owners | ✓ hash-verified trust, quarantine | ✓ rule-set version per review, expiring waivers |

**Sources:**
- Copilot: [GitHub changelog](https://github.blog/changelog/2026-04-02-copilot-organization-custom-instructions-are-generally-available/)
- Cursor: [Cursor docs](https://cursor.com/docs/rules)
- Claude Code: [Claude Code docs](https://code.claude.com/docs/en/managed-settings)
- Packmind: [user guide](https://packmindhub.github.io/packmind)
- CodeRabbit: [pricing](https://www.coderabbit.ai/pricing)

Packmind is the closest open-source alternative and also positions itself on governance. Canon differs in three ways:

1. **Live memory:** decisions come out of agent sessions as they happen, not out of files synced into each repo.
2. **Trust:** agents obey a decision only if the ledger approved it and its text still hashes to the approved version.
3. **Evidence:** every review records the rule set it was checked against, and waivers expire.

## 8. Risks and how we handle them

- **Vendors build cross-tool memory themselves.** Canon is neutral, sits on open standards (MCP, AGENTS.md) and keeps its value in governance and evidence. A single vendor has little reason to build that for its competitors' agents.
- **Agents ignore instructions.** The check that matters is deterministic: `canon review` in the hook and in CI blocks the merge whatever the agent did.
- **Dependence on Meko.** `mekokit` isolates every Meko call behind one client. Meko can be self-hosted under Apache-2.0, and the ledger is plain SQL (SQLite, Postgres or YugabyteDB).
- **Small measured effect so far.** The pilot is designed to measure it on the customer's own code before any org-wide purchase.

## 9. Roadmap

1. **GitHub App:** approvals, waivers and review results as PR checks.
2. **Slack approvals.**
3. **SSO and SCIM** through Meko Pro.
4. **Semgrep rules generated from approved decisions:** today, generated from the documented standards.
5. **More languages** than Python.
6. **Copilot** connected through AGENTS.md plus MCP.
7. **Evidence streamed to SIEM:** Meko Enterprise lists audit-log streaming.
