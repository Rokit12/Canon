"""canon CLI

  python -m canon.cli connect --client claude-code,codex,cursor,opencode --repo ~/code/orders-service
  python -m canon.cli verify
  python -m canon.cli review --diff my.patch [--title "PR #12"]
  git diff main | python -m canon.cli review --diff -

Canon for Enterprise (org → team → repo, governed decisions):
  python -m canon.cli org setup                          # register the org in org.json, seed each layer's datapack
  python -m canon.cli org effective --repo-name refunds-service
  python -m canon.cli org connect --repo-name refunds-service --client cursor,codex --repo <path>
  python -m canon.cli decisions list | propose | approve D-002 --by "priya@acme (payments lead)" | reject
  python -m canon.cli waive D-001 --repo-name refunds-service --path app/legacy_bank.py --days 30 --by ... --reason ...
  python -m canon.cli review --org --repo-name refunds-service --diff -   # blocking/waived/advisory + evidence row
  python -m canon.cli drift --repo <path> [--repo-name refunds-service]  # rules files vs team memory
  python -m canon.cli report [--out evidence.md]          # evidence report + ROI model
"""
import argparse
import json
import sys

from .app import DP, build
from .connect import CLIENTS, connect, verify


def main() -> None:
    p = argparse.ArgumentParser(prog="canon")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("connect", help="register Meko in real coding agents (official installer) + team rules")
    c.add_argument("--client", required=True, help="comma list: " + ",".join(CLIENTS))
    c.add_argument("--repo", default=".")
    c.add_argument("--datapack", default=DP)
    c.add_argument("--manual", action="store_true", help="write configs by hand instead of running Meko's installer")
    v = sub.add_parser("verify", help="ask each installed coding agent whether Meko is connected")
    v.add_argument("--client", default=",".join(CLIENTS))
    v.add_argument("--repo", default=".")
    r = sub.add_parser("review", help="review a diff against team standards and decisions in Meko")
    r.add_argument("--diff", required=True, help="patch file, or - for stdin")
    r.add_argument("--title", default="local diff")
    r.add_argument("--repo", default=".", help="repository the diff applies to (Semgrep reads the changed files there)")
    r.add_argument("--org", action="store_true", help="review against the governed org/team/repo rules and record evidence")
    r.add_argument("--repo-name", help="repo name in org.json (with --org)")
    h = sub.add_parser("install-hook", help="block commits that violate team standards/decisions")
    h.add_argument("--repo", default=".")
    o = sub.add_parser("org", help="Canon for Enterprise: org setup, effective rules, governed connect")
    o.add_argument("what", choices=["setup", "effective", "connect", "share-plan"])
    o.add_argument("--apply", action="store_true", help="with share-plan: send the Meko invites (one per person per datapack)")
    o.add_argument("--repo-name")
    o.add_argument("--repo", default=".")
    o.add_argument("--client", default="claude-code")
    d = sub.add_parser("decisions", help="the decision ledger: list, propose, approve, reject, preview")
    d.add_argument("what", choices=["list", "propose", "approve", "reject", "preview"])
    d.add_argument("id", nargs="?")
    d.add_argument("--by", default="")
    d.add_argument("--level", default="")
    d.add_argument("--text", default="")
    d.add_argument("--reason", default="")
    d.add_argument("--check", default="", help="regex the reviewer flags once the decision is approved (e.g. 'datetime\\.utcnow\\(')")
    w = sub.add_parser("waive", help="time-boxed exception to a rule for one repo (and path)")
    w.add_argument("rule")
    w.add_argument("--repo-name", required=True)
    w.add_argument("--path", default="")
    w.add_argument("--days", type=int, default=30)
    w.add_argument("--by", required=True)
    w.add_argument("--reason", required=True)
    dr = sub.add_parser("drift", help="find rules files that contradict team memory or aren't connected to it")
    dr.add_argument("--repo", default=".")
    dr.add_argument("--repo-name")
    cb = sub.add_parser("cbom", help="cryptographic inventory for post-quantum migration (CycloneDX 1.6-style)")
    cb.add_argument("--repo", default=".")
    cb.add_argument("--out", default="", help="write the CycloneDX JSON here")
    rp = sub.add_parser("report", help="evidence report (controls, approvers, rule-set versions) and ROI model")
    rp.add_argument("--out", default="")
    a = p.parse_args()
    if a.cmd == "cbom":
        from .cbom import report as cbom_report, scan as cbom_scan, to_cyclonedx
        res = cbom_scan(a.repo)
        print(cbom_report(res))
        if a.out:
            open(a.out, "w").write(json.dumps(to_cyclonedx(res), indent=1))
            print("wrote", a.out)
        sys.exit(1 if res["summary"]["quantum_vulnerable"] else 0)
    if a.cmd in ("org", "decisions", "waive", "drift", "report") or (a.cmd == "review" and a.org):
        return enterprise(a)
    if a.cmd == "connect":
        out = connect(a.client.split(","), a.repo, a.datapack, manual=a.manual)
        for line in (out["installer"] or {}).get("checks", []):
            print(line)
        for f in out["written"]:
            print("wrote", f)
        print("Set MEKO_API_KEY in your environment, then restart the clients.")
    elif a.cmd == "install-hook":
        import os
        from pathlib import Path
        src = (Path(__file__).parent / "ci" / "pre-commit").read_text().replace("__CANON_HOME__", str(Path(__file__).resolve().parents[1]))
        dst = Path(a.repo) / ".git" / "hooks" / "pre-commit"
        dst.write_text(src)
        os.chmod(dst, 0o755)
        print("installed", dst)
    elif a.cmd == "verify":
        for client, status in verify(a.client.split(","), a.repo).items():
            print(f"{client:<12} {status}")
    else:
        diff = sys.stdin.read() if a.diff == "-" else open(a.diff).read()
        app = build()
        res = app.review_diff(diff, a.title, a.repo)
        app.meko.drain()
        for v in res["violations"]:
            where = f"{v['file']}:{v['line']}  " if v.get("file") else ""
            print(f"{v['rule']:<10} {v['title']}\n           {where}{v['code']}")
        print(f"{len(res['violations'])} finding(s) ({res['engine']})")
        sys.exit(1 if res["violations"] else 0)


def enterprise(a) -> None:
    import datetime as dt
    import json as _json

    from .enterprise import build as build_ent
    from .governance import GovernanceError
    app = build_ent()
    gov = app.gov
    gov.today = dt.date.today().isoformat()
    try:
        if a.cmd == "org":
            if a.what == "setup":
                print(_json.dumps(app.do_setup({}), indent=1))
            elif a.what == "share-plan":
                plan = gov.share_plan()
                for r in plan:
                    print(f"{r['role']:<12} {r['datapack']:<30} {r['email']:<50} {r['why']}")
                if a.apply:
                    for r in gov.apply_share_plan(plan):
                        print(f"{r['result']:<8} {r['email']} → {r['datapack']} ({r['role']}) {'' if r['result'] == 'invited' else r['detail']}")
                else:
                    print(f"{len(plan)} grant(s). Add --apply to send the Meko invites (each person must accept).")
            elif a.what == "effective":
                for rid, r in sorted(gov.effective(a.repo_name).items()):
                    w = f"  waived until {r['waiver']['expires']}" if r["waiver"] else ""
                    print(f"{rid:<10} {r['enforcement']:<9} {r['level']:<22} {r['title']}{w}")
                print("rule-set", gov.version(a.repo_name))
            else:
                from pathlib import Path
                for c in a.client.split(","):
                    f = {"claude-code": "CLAUDE.md", "cursor": ".cursor/rules/canon.mdc"}.get(c, "AGENTS.md")
                    p = Path(a.repo) / f
                    p.parent.mkdir(parents=True, exist_ok=True)
                    old = p.read_text().split("## Team context lives in Meko")[0].rstrip() if p.exists() else ""
                    p.write_text((old + "\n\n" if old else "") + gov.agent_instructions(c, a.repo_name))
                    print("wrote", p)
        elif a.cmd == "decisions":
            if a.what == "list":
                for r in gov.ledger():
                    print(f"{r['id']:<10} {r['status']:<11} {r['level']:<22} {r['decided_by'] or r['proposed_by'] or '':<30} {r['title']}")
            elif a.what == "propose":
                repo = a.level.split(":", 1)[1] if a.level.startswith("repo:") else gov.repos_under(a.level)[0]
                sc = app.scopes[next(k for k in app.scopes if k.startswith("gov|") and k.endswith(":" + repo))]
                case = app.tracer.case(f"cli:propose:{a.id}", f"propose {a.id}")
                print(gov.propose(sc, case, a.id, a.text, a.level, a.by or sc.agent_id, a.check))
            elif a.what == "approve":
                print(gov.approve(a.id, a.by))
            elif a.what == "reject":
                gov.reject(a.id, a.by, a.reason)
                print("rejected", a.id)
            else:
                from .governance import ORG
                print(_json.dumps(gov.preview(a.id, ORG / app.org.get("corpus", "repos"), app.amp.fork(f"preview-{a.id}") if app.amp else None), indent=1))
        elif a.cmd == "waive":
            print(gov.waive(a.rule, a.repo_name, a.by, a.reason, a.days, a.path))
        elif a.cmd == "drift":
            from .drift import scan
            rules = set(gov.effective(a.repo_name)) if a.repo_name else None
            extra = {rid: d["contra"] for rid, d in app.org.get("defs", {}).items() if d.get("contra")}
            found = scan(a.repo, rules, gov.version(a.repo_name) if a.repo_name else None, extra)
            for f in found:
                print(f"{f['kind']:<13} {f['file']}:{f['line']}  {f['rule']}  {f['text']}")
            print(f"{len(found)} finding(s)")
            sys.exit(1 if any(f["kind"] == "contradiction" for f in found) else 0)
        elif a.cmd == "report":
            from .report import evidence_report
            md, _ = evidence_report(app)
            if a.out:
                open(a.out, "w").write(md)
                print("wrote", a.out)
            else:
                print(md)
        else:  # review --org
            diff = sys.stdin.read() if a.diff == "-" else open(a.diff).read()
            files: dict[str, str] = {}
            cur = None
            for l in diff.splitlines():
                if l.startswith("+++ "):
                    cur = l[4:].strip().removeprefix("b/")
                elif cur and l.startswith("+") and not l.startswith("+++"):
                    files[cur] = files.get(cur, "") + l[1:] + "\n"
            res = gov.review(a.repo_name, a.title, files, "canon:reviewer")
            for k in ("blocking", "waived", "advisory"):
                for v in res[k]:
                    extra = f" (waiver {v['waiver']} until {v['expires']})" if k == "waived" else ""
                    print(f"{k:<9} {v['rule']:<9} {v['file']}:{v['line']}  {v['code']}{extra}")
            print(f"{res['verdict']} · rule-set {res['ruleset']} · evidence {res['evidence']}")
            sys.exit(1 if res["blocking"] else 0)
    except GovernanceError as e:
        print("refused:", e)
        sys.exit(2)
    finally:
        app.meko.drain()


if __name__ == "__main__":
    main()
