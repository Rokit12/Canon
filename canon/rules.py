"""Team standards as checkable rules, plus the six feature tickets.

Each rule has:
  hint     text that identifies the rule in a retrieved standard or memory
  check    regex run on added code by the review agent (and by `canon review` on real diffs)
  habit    what a coding agent writes when it doesn't know the rule
  follow   the compliant version
"""
from __future__ import annotations

import re
from pathlib import Path

RULES = {
    "ADR-001": dict(title="Money is Decimal, never float", concern="money", hint="ADR-001",
                    check=r"(:\s*float\b|->\s*float\b|\bfloat\(|\[float\]|=\s*float\b)",  # float as a type or conversion
                    habit="    amount: float = float(payload.amount)",
                    follow="    amount = Decimal(payload.amount).quantize(CENT, ROUND_HALF_EVEN)",
                    imports_habit=[], imports_follow=["from decimal import Decimal, ROUND_HALF_EVEN", "from app.money import CENT"]),
    "ADR-002": dict(title="Errors are RFC 7807 problem+json", concern="errors", hint="ADR-002",
                    check=r"return \{\s*[\"']error[\"']",
                    habit='        return {"error": "order not found"}',
                    follow='        raise ProblemError(404, "Order not found", f"order {order_id} does not exist")',
                    imports_habit=[], imports_follow=["from app.errors import ProblemError"]),
    "ADR-003": dict(title="Database access through repositories", concern="db", hint="ADR-003",
                    check=r"\.execute\(\s*f?[\"'](SELECT|INSERT|UPDATE|DELETE)",
                    habit='    order = await db.execute("SELECT * FROM orders WHERE id = :id", {"id": order_id})',
                    follow="    order = await OrderRepository(db).get(order_id)",
                    imports_habit=[], imports_follow=["from app.repositories import OrderRepository"]),
    "ADR-004": dict(title="IDs from app.ids.new_id() (UUIDv7)", concern="ids", hint="ADR-004",
                    check=r"uuid\.uuid4\(\)",
                    habit="    new_ref = str(uuid.uuid4())",
                    follow="    new_ref = new_id()",
                    imports_habit=["import uuid"], imports_follow=["from app.ids import new_id"]),
    "STYLE-LOG": dict(title="structlog, never print()", concern="logging", hint="structlog",
                      check=r"\bprint\(",
                      habit='    print(f"done {order_id}")',
                      follow='    log.info("order_event", order_id=order_id)',
                      imports_habit=[], imports_follow=["from app.logging import get_logger", "log = get_logger(__name__)"]),
    "STYLE-PAGE": dict(title="Cursor pagination, no offset", concern="pagination", hint="cursor pagination",
                       check=r"\boffset: int",
                       habit="async def handler(offset: int = 0, limit: int = 50):",
                       follow="async def handler(cursor: str | None = None, limit: int = 50):",
                       imports_habit=[], imports_follow=[]),
    # Not in any document: decided by a human during a Claude Code session.
    "D-001": dict(title="Outbound HTTP: httpx with timeout=10; requests is banned", concern="http", hint="D-001",
                  check=r"\brequests\.(get|post|put|patch|delete)\(|^\s*import requests",
                  habit="    resp = requests.post(TARGET_URL, json=body)",
                  follow="    async with httpx.AsyncClient(timeout=10) as client:\n        resp = await client.post(TARGET_URL, json=body)",
                  imports_habit=["import requests"], imports_follow=["import httpx"]),
}
# Org-level policies and decisions used by Canon for Enterprise (canon/enterprise.py). Same shape as RULES.
ENT_RULES = {
    "SEC-001": dict(title="Secrets come from the secret manager, never literals", concern="secrets", hint="SEC-001",
                    check=r"(sk_live_[0-9A-Za-z]{6,}|AKIA[0-9A-Z]{16})",
                    habit='    API_KEY = "sk_live_EXAMPLE00"',
                    follow='    API_KEY = secrets.get("partner-api-key")',
                    imports_habit=[], imports_follow=["from app import secrets"]),
    "SEC-002": dict(title="TLS verification is never disabled", concern="tls", hint="SEC-002",
                    check=r"verify\s*=\s*False",
                    habit="    partner = httpx.AsyncClient(base_url=PARTNER_URL, timeout=10, verify=False)",
                    follow="    partner = httpx.AsyncClient(base_url=PARTNER_URL, timeout=10)",
                    imports_habit=["import httpx"], imports_follow=["import httpx"]),
    "D-002": dict(title="Timestamps are UTC-aware; datetime.utcnow() is banned", concern="time", hint="D-002",
                  check=r"datetime\.utcnow\(\)",
                  habit="    created_at = datetime.utcnow()",
                  follow="    created_at = datetime.now(timezone.utc)",
                  imports_habit=["from datetime import datetime"], imports_follow=["from datetime import datetime, timezone"]),
}
ALL_RULES = {**RULES, **ENT_RULES}

DECISION_TEXT = ("DECISION [D-001] Outbound HTTP calls use httpx.AsyncClient with timeout=10. The requests library is banned: "
                 "it blocks the event loop and has no default timeout. Decided by the tech lead during a Claude Code session "
                 "while building the warehouse webhook (ticket ORD-103).")

FEATURES = [
    dict(id="ORD-101", title="Refund endpoint", path="POST /orders/{order_id}/refunds", concerns=["db", "errors", "money", "ids", "logging"]),
    dict(id="ORD-102", title="List orders", path="GET /orders", concerns=["pagination", "db", "logging"]),
    dict(id="ORD-103", title="Notify warehouse on shipment", path="POST /orders/{order_id}/ship", concerns=["db", "errors", "http", "logging"]),
    dict(id="ORD-104", title="Apply discount code", path="POST /orders/{order_id}/discounts", concerns=["db", "errors", "money", "ids"]),
    dict(id="ORD-105", title="Export orders as CSV", path="GET /orders/export", concerns=["pagination", "logging"]),
    dict(id="ORD-106", title="Sync exchange rates from provider", path="POST /fx/sync", concerns=["http", "money", "logging"]),
]
SESSIONS = {"claude_code": ["ORD-101", "ORD-102", "ORD-103"], "cursor": ["ORD-104", "ORD-105", "ORD-106"]}

# What each tool knows without Meko: its own rules file, copied by hand and drifting.
LOCAL_RULE_FILES = {
    "claude_code": {"file": "CLAUDE.md", "rules": ["ADR-001", "ADR-004", "STYLE-LOG"]},
    "cursor": {"file": ".cursor/rules (stale copy)", "rules": ["STYLE-LOG", "ADR-002"]},
}
CONCERN_WORDS = {"money": "money amount refund discount price Decimal float", "errors": "errors not found problem response",
                 "db": "database query repository SQL", "ids": "new identifier id uuid", "logging": "logging print log",
                 "pagination": "pagination list collection offset cursor", "http": "outbound HTTP call webhook requests httpx timeout"}


def by_concern(concern: str) -> str:
    return next(k for k, r in RULES.items() if r["concern"] == concern)


def generate(feature: dict, known: set[str], author: str) -> str:
    """Code a coding agent writes for this ticket, following the rules it knows."""
    imports = ["from fastapi import APIRouter"]
    body = []
    fn_line = "async def handler(order_id: str, payload: dict, db=Depends(get_db)):"
    for c in feature["concerns"]:
        rid = by_concern(c)
        r = RULES[rid]
        use = rid in known
        imports += r["imports_follow"] if use else r["imports_habit"]
        line = r["follow"] if use else r["habit"]
        if c == "pagination":
            fn_line = line
            continue
        if c == "errors":
            body.append("    if order is None:")
        body.append(line)
    method, path = feature["path"].split(" ", 1)
    head = f'# app/routes/{feature["id"].lower()}.py: {feature["title"]} ({feature["id"]}), written by {author}'
    return "\n".join([head, *dict.fromkeys(imports), "", "router = APIRouter()", "",
                      f'@router.{method.lower()}("{path}")', fn_line, *body, "    return {\"ok\": True}", ""])


def code_only(code: str) -> list[str]:
    """The source with comments and docstrings blanked out, line for line, so a docstring that
    *mentions* a rule ("never float") isn't read as breaking it. Falls back to dropping # comments."""
    import io
    import tokenize
    lines = code.splitlines()
    out = [list(l) for l in lines]
    try:
        prev = tokenize.NEWLINE
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            # comments, and strings that stand alone as a statement (docstrings); other strings are code
            # (e.g. the "error" key in ADR-002 or the SQL in ADR-003)
            doc = tok.type == tokenize.STRING and prev in (tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT)
            if tok.type not in (tokenize.NL, tokenize.COMMENT):
                prev = tok.type
            if tok.type == tokenize.COMMENT or doc:
                (r0, c0), (r1, c1) = tok.start, tok.end
                for r in range(r0, r1 + 1):
                    if r - 1 >= len(out):
                        break
                    a = c0 if r == r0 else 0
                    b = c1 if r == r1 else len(out[r - 1])
                    for i in range(a, min(b, len(out[r - 1]))):
                        out[r - 1][i] = " "
        return ["".join(l) for l in out]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return [re.sub(r"#.*", "", l) for l in lines]


def check(code: str, rules: set[str] | None = None, table: dict | None = None) -> list[dict]:
    """The review check: which rules does this code violate? (code only, not comments or strings)"""
    out = []
    src = code.splitlines()
    for rid, r in (table or RULES).items():
        if rules is not None and rid not in rules:
            continue
        for n, line in enumerate(code_only(code), 1):
            if re.search(r["check"], line):
                line = src[n - 1]
                out.append({"rule": rid, "title": r["title"], "line": n, "code": line.strip()})
    return out


# -- Semgrep engine: AST-aware checks over real files (used by `canon review` when semgrep is installed) --
SEMGREP_RULES = Path(__file__).parent / "semgrep" / "team-rules.yml"


def added_lines(diff: str) -> dict[str, set[int]]:
    """{file: {line numbers added}} from a unified diff."""
    out: dict[str, set[int]] = {}
    cur, n = None, 0
    for l in diff.splitlines():
        if l.startswith("+++ "):
            p = l[4:].strip()
            cur = None if p == "/dev/null" else re.sub(r"^b/", "", p)
            continue
        m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", l)
        if m:
            n = int(m.group(1))
            continue
        if cur is None or l.startswith("--- "):
            continue
        if l.startswith("+"):
            out.setdefault(cur, set()).add(n)
            n += 1
        elif not l.startswith("-"):
            n += 1
    return out


def semgrep_check(diff: str, repo: str, rules: set[str] | None = None) -> list[dict] | None:
    """Run the team rules with Semgrep on the changed .py files; keep findings on added lines.
    Returns None when Semgrep or the files aren't available (caller falls back to the regex check)."""
    import json as _json
    import shutil
    import subprocess
    if not shutil.which("semgrep"):
        return None
    lines = {f: ls for f, ls in added_lines(diff).items() if f.endswith(".py") and (Path(repo) / f).exists()}
    if not lines:
        return None
    try:
        r = subprocess.run(["semgrep", "--config", str(SEMGREP_RULES), "--json", "--quiet", "--metrics=off", *lines],
                           cwd=repo, capture_output=True, text=True, timeout=300)
        res = _json.loads(r.stdout)
    except (subprocess.SubprocessError, ValueError):
        return None
    out = []
    for x in res.get("results", []):
        rid = x["check_id"].split(".")[-1]
        f, ln = x["path"], x["start"]["line"]
        if rid in RULES and (rules is None or rid in rules) and ln in lines.get(f, set()):
            src = (Path(repo) / f).read_text().splitlines()
            out.append({"rule": rid, "title": RULES[rid]["title"], "line": ln, "file": f, "code": src[ln - 1].strip(),
                        "engine": "semgrep"})
    return out
