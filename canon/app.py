"""Canon — Theme 1, "One Memory, Every Coding Agent"."""
from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

from mekokit import App, Ctx, Scope, kb, tokens, trusted

from .rules import (CONCERN_WORDS, DECISION_TEXT, FEATURES, LOCAL_RULE_FILES, RULES, SESSIONS, check, generate,
                    semgrep_check)

HERE = Path(__file__).parent
DP = "canon-orders-service"
REPO = "orders-service"
CLIENTS = {"claude_code": f"claude_code:{REPO}", "cursor": f"cursor:{REPO}", "codex": f"codex:{REPO}"}
DOC_RULES = {"ADR-001", "ADR-002", "ADR-003", "ADR-004", "STYLE-LOG", "STYLE-PAGE"}


def code_block(text: str) -> str:
    """The code inside a model reply (first fenced block, or the whole reply)."""
    m = re.search(r"```(?:python|py)?[ \t]*\n(.*?)(?:```|\Z)", text, re.S)  # closing fence may be cut off
    return (m.group(1) if m else text).strip() + "\n"


class Canon(App):
    slug = "canon"
    name = "Canon"
    theme = "Theme 1 · Coding agents and ADLC"
    tagline = "teach the standard once; every coding agent follows it"
    feed_title = "Tickets"
    steps = [
        {"id": "codify", "label": "Codify the project", "sub": "ADRs + style guide → datapack"},
        {"id": "session_claude", "label": "Session 1 · Claude Code", "sub": "ORD-101..103, human decides D-001"},
        {"id": "session_cursor", "label": "Session 2 · Cursor", "sub": "ORD-104..106, same datapack"},
        {"id": "baseline", "label": "Same tickets without Meko", "sub": "each tool's own rules file", "primary": False},
        {"id": "review_pr", "label": "canon review on a PR", "sub": "review agent vs team memory", "primary": False},
    ]
    metric_columns = ["Without Meko", "With Meko"]

    def __init__(self, ctx: Ctx):
        super().__init__(ctx)
        self.scopes = {c: Scope(self.meko, aid, read={DP}, write={DP}) for c, aid in CLIENTS.items()}
        self.scopes["reviewer"] = Scope(self.meko, "canon:reviewer", read={DP})
        Path(ctx.s.data_dir).mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(Path(ctx.s.data_dir) / "canon.db"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE IF NOT EXISTS runs(mode TEXT, id TEXT, data TEXT, case_id TEXT, PRIMARY KEY(mode, id))")
        self.feat = {f["id"]: f for f in FEATURES}

    def meta(self) -> dict:
        return {**super().meta(), "feed_title": self.feed_title}

    # -- actions ------------------------------------------------------------------------
    def do_codify(self, _: dict) -> dict:
        docs = {p.name: p.read_text() for p in sorted((HERE / "standards").glob("*.md"))}
        return kb.seed(self.meko, DP, docs, "canon:librarian")

    def do_session_claude(self, _: dict) -> None:
        self._session("claude_code", meko=True)

    def do_session_cursor(self, _: dict) -> None:
        self._session("cursor", meko=True)

    def do_baseline(self, _: dict) -> None:
        self._decided_baseline = set()
        for client in SESSIONS:
            self._session(client, meko=False)

    def do_review_pr(self, _: dict) -> dict:
        diff = (HERE / "sample_pr.patch").read_text()
        return self.review_diff(diff, "PR #42 add loyalty points")

    def reset(self) -> None:
        self.db.execute("DELETE FROM runs")
        self.db.commit()
        self.meko.delete_memories(DP, set(CLIENTS.values()))

    # -- knowledge -----------------------------------------------------------------------
    def known_rules(self, sc: Scope, case, query: str) -> tuple[set[str], list[dict]]:
        """Rules this agent learns from the shared datapack for this task."""
        # one lookup per concern: hosted KB search keeps only results close to the best match,
        # so a single query mixing five concerns returns just the strongest one
        concerns = [c for c in CONCERN_WORDS if CONCERN_WORDS[c] in query]
        knowledge, memory = [], []
        for c in concerns or [None]:
            res = sc.context_search(CONCERN_WORDS[c] if c else query, DP, case, limit=6)
            knowledge += res["knowledge"]
            memory += res["memory"]
        res = {"knowledge": knowledge, "memory": list({m["id"]: m for m in memory}.values())}
        found, sources = set(), []
        for k in res["knowledge"]:
            text = k.get("chunk_text", "")
            for rid, r in RULES.items():
                if rid in DOC_RULES and r["hint"].lower() in text.lower() and rid not in found:
                    found.add(rid)
                    sources.append({"rule": rid, "from": kb.source_of(text), "type": "standard"})
        for m in res["memory"]:
            if trusted(m, {"decision"}, set(CLIENTS.values()), {"decision": "DECISION ["}):
                for rid, r in RULES.items():
                    if r["hint"] in m["memory"] and rid not in found:
                        found.add(rid)
                        sources.append({"rule": rid, "from": f"memory {m['id'][:8]} by {m['agent_id']}", "type": "decision"})
        return found, sources

    def all_rules(self, case) -> set[str]:
        """Reviewer: every standard and decision in the datapack."""
        sc = self.scopes["reviewer"]
        rules = set()
        for k in sc.knowledge_search("architecture decision record standard check style guide", DP, case, limit=20):
            rules |= {rid for rid, r in RULES.items() if rid in DOC_RULES and r["hint"].lower() in k.get("chunk_text", "").lower()}
        for m in sc.memory_get_all(DP, case):
            if trusted(m, {"decision"}, set(CLIENTS.values()), {"decision": "DECISION ["}):
                rules |= {rid for rid, r in RULES.items() if r["hint"] in m["memory"]}
        promoted = self.meko.memory_get_all(DP, promoted=True)
        for p in promoted:
            rules |= {rid for rid, r in RULES.items() if rid in DOC_RULES and r["hint"].lower() in p["memory"].lower()}
        return rules

    # -- one session -------------------------------------------------------------------------
    def _session(self, client: str, meko: bool) -> None:
        ids = SESSIONS[client]
        session_known: set[str] = set()
        for i, fid in enumerate(ids):
            self.progress(f"{client} · {fid}{'' if meko else ' (no Meko)'}", i, len(ids))
            self._build(client, self.feat[fid], meko, session_known)

    def _decided(self) -> bool:
        if getattr(self, "_decided_baseline", None) is not None and "D-001" in self._decided_baseline:
            return True
        return bool(self.db.execute("SELECT 1 FROM runs WHERE id='ORD-103'").fetchone())

    def _build(self, client: str, f: dict, meko: bool, session_known: set[str]) -> dict:
        author = CLIENTS[client]
        mode = "meko" if meko else "baseline"
        case = self.tracer.case(f"{mode}:{f['id']}", f"{f['id']} {f['title']} · {client} · {mode}") if meko else None
        rec: dict = {"client": client, "feature": f["id"], "rework": 0, "human": [], "sources": []}
        query = f"{f['title']} {f['path']} " + " ".join(CONCERN_WORDS[c] for c in f["concerns"])

        # 1. plan: what does this agent know?
        if meko:
            t0 = time.perf_counter()
            known, sources = self.known_rules(self.scopes[client], case, query)
            case.step("planner", "read team context", {"query": query, "datapack": DP}, sources,
                      f"{client} pulled {len(known)} applicable rules from the shared datapack: {', '.join(sorted(known)) or 'none'}",
                      kind="retrieval", ms=(time.perf_counter() - t0) * 1000)
            rec["sources"] = sources
        else:
            known = set(LOCAL_RULE_FILES[client]["rules"])
            sources = [{"rule": r, "from": LOCAL_RULE_FILES[client]["file"], "type": "local file"} for r in known]
        known |= session_known
        relevant = {k for k in known if RULES[k]["concern"] in f["concerns"]}

        # 2. code
        draft = generate(f, relevant, author)
        prompt = (f"Ticket {f['id']}: {f['title']} ({f['path']}) in the orders-service FastAPI app. It touches: "
                  f"{', '.join(f['concerns'])}.\n"
                  + ("Team rules and decisions you retrieved (follow all of them):\n" + "\n".join(
                      f"- {r}: {RULES[r]['title']}" for r in sorted(relevant)) if relevant else "No team rules were provided.")
                  + "\nReply with only the Python code of the route module.")
        c = self.llm.complete(f"You are {client}, a coding agent. Write a complete FastAPI route module for the ticket.",
                              prompt, lambda: draft, max_tokens=4000)
        code = code_block(c.text) if not c.estimated else draft
        first = check(code)
        rec["first_draft_violations"] = sorted({v["rule"] for v in first if v["rule"] != "D-001" or self._decided() or f["id"] == "ORD-103"})
        if case:
            case.step(client, "write code", {"ticket": f["id"], "rules_applied": sorted(relevant)}, {"code": code},
                      f"draft follows {', '.join(sorted(relevant)) or 'no team rules'}; "
                      f"{len(rec['first_draft_violations'])} violation(s) by the full team rule set",
                      tokens_in=c.tokens_in, tokens_out=c.tokens_out, model=c.model)

        # 3. automated review
        reviewer_rules = self.all_rules(case) if meko else set(LOCAL_RULE_FILES[client]["rules"]) | session_known
        flagged = check(code, reviewer_rules)
        if case:
            case.step("reviewer", "review against team memory", {"rules_checked": sorted(reviewer_rules)}, flagged,
                      f"{len(flagged)} violation(s): " + ", ".join(f"{v['rule']} line {v['line']}" for v in flagged) if flagged
                      else "no violations of the team's standards and decisions", kind="tool")
        if flagged:
            rec["rework"] += 1
            relevant |= {v["rule"] for v in flagged}
            code = generate(f, relevant, author)
            if case:
                case.step(client, "fix review findings", {"fixing": [v["rule"] for v in flagged]}, {"code": code},
                          "rework cycle 1: applied the reviewer's findings", tokens_in=tokens.count(code), tokens_out=tokens.count(code))

        # 4. human review: catches whatever is left, and decides new standards
        team_rules = set(DOC_RULES) | ({"D-001"} if (self._decided() or f["id"] == "ORD-103") else set())
        left = list({v["rule"]: v for v in check(code, team_rules)}.values())  # one correction per rule
        for v in left:
            rec["human"].append(v["rule"])
            session_known.add(v["rule"])
            if case:
                case.step("tech_lead", f"human correction · {v['rule']}", v, {"rule": RULES[v["rule"]]["title"]},
                          ("NEW team decision: " if v["rule"] == "D-001" and f["id"] == "ORD-103" else "repeated correction: ")
                          + RULES[v["rule"]]["title"], kind="human")
        if left:
            rec["rework"] += 1
            code = generate(f, relevant | {v["rule"] for v in left}, author)
        if f["id"] == "ORD-103" and "D-001" in rec["human"]:
            if meko:
                mid = self.scopes[client].remember(DECISION_TEXT, DP, case, {"kind": "decision", "rule": "D-001", "ticket": f["id"]})
                case.step(client, "save team decision", {"datapack": DP}, {"memory_id": mid},
                          "decision saved once to Meko; every connected agent will recall it", kind="memory_write")
            else:
                self._decided_baseline = getattr(self, "_decided_baseline", set()) | {"D-001"}

        # 5. merge
        rec["merged_violations"] = sorted({v["rule"] for v in check(code, team_rules)})
        rec["code"] = code
        if case:
            case.artifact(f"{f['id']}.py", code.encode(), "text/x-python")
            case.step("merge", "merge to main", {"ticket": f["id"]}, {"violations_merged": rec["merged_violations"]},
                      f"merged after {rec['rework']} rework cycle(s), {len(rec['human'])} human correction(s)")
        self.db.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,?)", (mode, f["id"], json.dumps(rec), case.id if case else None))
        self.db.commit()
        return rec

    # -- canon review on any diff ---------------------------------------------------------------
    def review_diff(self, diff: str, title: str, repo: str | None = None) -> dict:
        case = self.tracer.case(f"review:{title}", f"review · {title}")
        added = "\n".join(l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))
        rules = self.all_rules(case)
        # Semgrep over the real files when it's installed and the repo is here; otherwise the regex check
        found = semgrep_check(diff, repo, rules) if repo else None
        engine = "semgrep" if found is not None else "regex"
        if found is None:
            found = check(added, rules)
        case.step("reviewer", "review diff", {"title": title, "rules_checked": sorted(rules), "engine": engine}, found,
                  (f"{len(found)} violation(s) of team standards/decisions" if found else "clean") + f" ({engine})", kind="tool")
        report = "\n".join([f"# canon review · {title}", ""] + [f"- **{v['rule']}** {v['title']}: `{v['code']}`" for v in found]
                           or ["No violations."])
        case.artifact("review.md", report.encode())
        self.db.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,?)", ("review", title, json.dumps({"found": found}), case.id))
        self.db.commit()
        return {"violations": found, "engine": engine}

    # -- read side -------------------------------------------------------------------------------
    def _runs(self, mode: str) -> list[dict]:
        return [json.loads(r["data"]) for r in self.db.execute("SELECT data FROM runs WHERE mode=? ORDER BY id", (mode,))]

    def metrics(self) -> list[dict]:
        cols = {"Without Meko": self._runs("baseline"), "With Meko": self._runs("meko")}

        def consistency(runs):
            if len(runs) < 6:
                return None
            by = {}
            for r in runs:
                for rid in RULES:
                    if RULES[rid]["concern"] in self.feat[r["feature"]]["concerns"]:
                        by.setdefault(rid, {}).setdefault(r["client"], []).append(rid not in r["first_draft_violations"])
            shared = [rid for rid, d in by.items() if len(d) == 2]
            same = [rid for rid in shared if all(all(v) for v in by[rid].values())]
            return round(len(same) / len(shared), 2) if shared else None

        def val(runs, fn):
            return fn(runs) if runs else None
        out = [
            {"label": "Violations in first drafts", "values": {k: val(v, lambda r: sum(len(x["first_draft_violations"]) for x in r)) for k, v in cols.items()}, "better": "lower"},
            {"label": "Rework cycles", "values": {k: val(v, lambda r: sum(x["rework"] for x in r)) for k, v in cols.items()}, "better": "lower"},
            {"label": "Human corrections", "values": {k: val(v, lambda r: sum(len(x["human"]) for x in r)) for k, v in cols.items()}, "better": "lower"},
            {"label": "Repeated corrections", "values": {k: val(v, lambda r: max(0, sum(len(x["human"]) for x in r) - len({h for x in r for h in x["human"]}))) for k, v in cols.items()}, "better": "lower"},
            {"label": "Rules followed by both agents", "unit": "%", "values": {k: consistency(v) for k, v in cols.items()}, "better": "higher"},
        ]
        out.append({"note": "Violations are measured with the full team rule set (6 documented standards + decision D-001 once the "
                            "tech lead makes it). 'Without Meko' = each tool uses only its own hand-copied rules file."})
        return out

    def items(self) -> list[dict]:
        out = []
        for r in self.db.execute("SELECT * FROM runs ORDER BY mode DESC, id"):
            d = json.loads(r["data"])
            if r["mode"] == "review":
                out.append({"id": f"review|{r['id']}", "title": r["id"], "subtitle": "canon review", "group": "PR",
                            "badge": f"{len(d['found'])} findings", "tone": "warn" if d["found"] else "good"})
                continue
            v = len(d["first_draft_violations"])
            out.append({"id": f"{r['mode']}|{r['id']}", "title": f"{d['feature']} {self.feat[d['feature']]['title']}",
                        "subtitle": d["client"], "group": "MEKO" if r["mode"] == "meko" else "NO MEKO",
                        "badge": "clean draft" if not v else f"{v} violation{'s' * (v > 1)}", "tone": "good" if not v else "warn",
                        "tag": "D-001" if "D-001" in d["human"] else ""})
        return out

    def item(self, item_id: str) -> dict:
        mode, key = item_id.split("|", 1)
        r = self.db.execute("SELECT * FROM runs WHERE mode=? AND id=?", (mode, key)).fetchone()
        if not r:
            return {}
        d = json.loads(r["data"])
        if mode == "review":
            return {"title": f"canon review · {key}", "badge": f"{len(d['found'])} findings", "tone": "warn" if d["found"] else "good",
                    "case_id": r["case_id"], "sections": [{"title": "Findings", "kind": "table", "data": {
                        "columns": ["rule", "title", "code"], "rows": [[v["rule"], v["title"], v["code"]] for v in d["found"]]}}]}
        f = self.feat[d["feature"]]
        return {
            "title": f"{f['id']} · {f['title']}", "subtitle": f"{d['client']} · {'with Meko' if mode == 'meko' else 'without Meko'} · {f['path']}",
            "badge": f"{len(d['first_draft_violations'])} draft violations", "tone": "good" if not d["first_draft_violations"] else "warn",
            "summary": ("Rules came from: " + "; ".join(f"{s['rule']} ← {s['from']}" for s in d["sources"])) if d["sources"] else "",
            "case_id": r["case_id"],
            "sections": [
                {"title": "Lifecycle", "kind": "kv", "data": {"first-draft violations": ", ".join(d["first_draft_violations"]) or "none",
                                                               "rework cycles": d["rework"], "human corrections": ", ".join(d["human"]) or "none",
                                                               "violations merged": ", ".join(d["merged_violations"]) or "none"}},
                {"title": "Merged code", "kind": "code", "data": d["code"]},
            ],
        }

    def replay(self, item_id: str) -> dict:
        mode, key = item_id.split("|", 1)
        r = self.db.execute("SELECT * FROM runs WHERE mode=? AND id=?", (mode, key)).fetchone()
        if not r or not r["case_id"]:
            return {"error": "no Meko trace for this run"}
        steps = self.tracer.from_meko(r["case_id"])
        code = next((s["output"]["code"] for s in steps if s.get("kind") == "agent" and s.get("label") == "write code"), None)
        rec = next((s for s in steps if s.get("label") == "review against team memory"), None)
        if code is None or rec is None:
            return {"error": "trace incomplete"}
        again = [v["rule"] for v in check(code, set(rec["input"]["rules_checked"]))]
        orig = [v["rule"] for v in rec["output"]]
        return {"source": "meko", "original": ", ".join(orig) or "clean", "replayed": ", ".join(again) or "clean",
                "reproduced": again == orig, "note": "re-ran the review on the draft and rule set recorded in the trace"}

    def memory_panels(self) -> list[dict]:
        mems = self.meko.memory_get_all(DP)
        decisions = [m for m in mems if trusted(m, {"decision"}, set(CLIENTS.values()), {"decision": "DECISION ["})]
        docs = self.meko.memory_get_all(DP, promoted=True)
        return [
            {"title": "Team decisions (memory)", "datapack": DP,
             "cards": [{"kind": "decision", "text": m["memory"], "by": m["agent_id"], "tone": "violet"} for m in decisions],
             "empty": "No decisions yet: run session 1."},
            {"title": "Standards (knowledge base)", "datapack": DP,
             "cards": [{"kind": kb.source_of(d["memory"]), "text": kb.strip_marker(d["memory"])[:200], "tone": "info"} for d in docs],
             "empty": "Codify the project first."},
        ]


def build(settings=None) -> Canon:
    return Canon(Ctx.build("canon", settings))
