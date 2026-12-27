"""Drift scan: do the rules files each coding tool reads still agree with the team's memory?

Teams copy standards into CLAUDE.md, AGENTS.md, .cursor/rules, .github/copilot-instructions.md and
GEMINI.md. The copies drift: one still says "use requests", another never got the new decision,
a third was never connected to Meko at all. `canon drift --repo <path>` finds three things:

  contradiction  the file tells agents to do what an effective rule bans (negated lines are skipped)
  unmanaged      the file has no Canon block, so the tool never searches the team datapack
  stale          the Canon block names a rule-set version older than the repo's current one
"""
from __future__ import annotations

import re
from pathlib import Path

RULE_FILES = ["CLAUDE.md", "AGENTS.md", "GEMINI.md", ".github/copilot-instructions.md", ".windsurfrules", ".clinerules"]
RULE_GLOBS = [".cursor/rules/*.mdc", ".github/instructions/*.instructions.md"]

# what an instruction that breaks each rule looks like in prose or snippets
CONTRA = {
    "D-001": [r"\buse (the )?requests\b", r"^\s*import requests\b", r"requests\.(get|post)\("],
    "ADR-001": [r"\bfloats? (for|to store) (money|amounts?|prices?)\b", r"amount:\s*float"],
    "STYLE-LOG": [r"\buse print\(", r"\bprint\(\) (for|to) (log|debug)"],
    "STYLE-PAGE": [r"\boffset pagination\b", r"\boffset: int\b"],
    "ADR-004": [r"\buuid\.?uuid4\(\)"],
    "SEC-001": [r"sk_live_[0-9A-Za-z]{6,}", r"AKIA[0-9A-Z]{16}"],
    "SEC-002": [r"verify\s*=\s*False", r"\bdisable (tls|ssl|certificate) verification\b"],
    "D-002": [r"datetime\.utcnow\(\)"],
}
NEGATION = re.compile(r"\b(never|don'?t|do not|must not|no longer|banned|avoid|forbidden|not allowed|instead of|deprecated)\b", re.I)
BLOCK = re.compile(r"(?P<body>Team context lives in Meko.*)", re.S)   # the block `canon connect` writes
VERSION = re.compile(r"rule-?set:?\s*(rs-[0-9a-f]{10})")


def rule_files(repo: Path) -> list[Path]:
    out = [repo / f for f in RULE_FILES if (repo / f).is_file()]
    for g in RULE_GLOBS:
        out += sorted(repo.glob(g))
    return out


def scan(repo: str | Path, rules: set[str] | None = None, current_version: str | None = None,
         extra: dict[str, list[str]] | None = None) -> list[dict]:
    """`extra`: contradiction patterns for an org's own rules (org JSON defs → "contra")."""
    repo = Path(repo)
    table = {**CONTRA, **(extra or {})}
    findings = []
    for f in rule_files(repo):
        text = f.read_text(errors="replace")
        rel = str(f.relative_to(repo))
        for n, line in enumerate(text.splitlines(), 1):
            if NEGATION.search(line):
                continue
            for rid, pats in table.items():
                if rules is not None and rid not in rules:
                    continue
                if any(re.search(p, line, re.I) for p in pats):
                    findings.append({"kind": "contradiction", "file": rel, "line": n, "rule": rid, "text": line.strip()[:160]})
        m = BLOCK.search(text)
        if not m:
            findings.append({"kind": "unmanaged", "file": rel, "line": 0, "rule": "", "text": "no Canon block: this tool never searches the team datapack"})
        elif current_version:
            v = VERSION.search(m.group("body"))
            if not v or v.group(1) != current_version:
                findings.append({"kind": "stale", "file": rel, "line": 0, "rule": "",
                                 "text": f"Canon block names {v.group(1) if v else 'no rule-set version'}; current is {current_version}"})
    return findings
