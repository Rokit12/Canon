"""canon CLI

  python -m canon.cli connect --client claude-code,codex,cursor,opencode --repo ~/code/orders-service
  python -m canon.cli verify
  python -m canon.cli review --diff my.patch [--title "PR #12"]
  git diff main | python -m canon.cli review --diff -
"""
import argparse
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
    h = sub.add_parser("install-hook", help="block commits that violate team standards/decisions")
    h.add_argument("--repo", default=".")
    a = p.parse_args()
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


if __name__ == "__main__":
    main()
