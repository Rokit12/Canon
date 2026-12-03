"""Connect real coding agents to the team's Meko datapack.

Two layers:
  1. MCP registration: Meko's official installer (`npx @yugabytedb/meko-mcp`)
     registers and validates the Meko server for each client (connectivity,
     tools/list, canary search). `--manual` writes the same config by hand in
     the format Meko documents (incl. the installer's User-Agent header).
  2. Team context: Canon adds a rules block telling each agent to search the
     team datapack before changing code and to save decisions once; agent ids
     follow Meko's `<client>:<repo-basename>` convention.

Verified on 2026-11-25 against hosted Meko with Claude Code 2.1, Codex CLI 0.172,
OpenCode 1.18 and Cursor (see docs/live/coding-agents-connect.log).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

MEKO_URL = "https://mcp.mekodata.ai/mcp"
CLIENTS = ("claude-code", "codex", "cursor", "opencode")
UA = "meko-mcp-installer/1.0"
RULES_FILES = {"claude-code": "CLAUDE.md", "codex": "AGENTS.md", "opencode": "AGENTS.md",
               "cursor": ".cursor/rules/meko-team-context.mdc"}


def agent_id(client: str, repo: str) -> str:
    return f"{client.replace('-', '_')}:{repo}"


CANON_HOME = Path(__file__).resolve().parents[1]


def datapack_uuid(datapack: str) -> str | None:
    """Hosted Meko tools take the datapack's UUID, not its name: resolve it once at connect time."""
    if not os.getenv("MEKO_API_KEY"):
        return None
    try:
        from mekokit import Meko, Settings
        return Meko(Settings()).dp(datapack)
    except Exception:
        return None


def rules_block(client: str, repo: str, datapack: str, dp_id: str | None = None) -> str:
    ident = (f"datapack_id `{dp_id}` (the datapack named `{datapack}`; Meko tools need this UUID, not the name)"
             if dp_id else f"the datapack named `{datapack}` (look up its UUID with `datapack_search` first; tools need the UUID)")
    return f"""## Team context lives in Meko (datapack `{datapack}`)

Use agent_id `{agent_id(client, repo)}` and {ident} for every Meko call.

Before changing code:
1. Call `context_search` with the task description. It returns the team's standards (ADRs, style guide)
   and the decisions other coding agents saved. If its knowledge bucket is empty, also call
   `knowledgebase_search` with the same query.
2. Follow every returned standard and `DECISION [...]` memory. They override your own habits.

When the user decides something new about how this codebase is built (a library, a pattern, a ban):
3. Save it once with `memory_add`, text starting `DECISION [D-nnn]`, metadata `{{"kind": "decision"}}`.
   Every other coding agent on this repo (Claude Code, Codex, Cursor, OpenCode) will follow it.

Before finishing: run `git add -N . && git diff | PYTHONPATH={CANON_HOME} python -m canon.cli review --diff - --repo .` and fix the findings.
"""


def _put_rules(root: Path, client: str, datapack: str, written: list[str], dp_id: str | None = None) -> None:
    rel = RULES_FILES[client]
    p = root / rel
    block = rules_block(client, root.resolve().name, datapack, dp_id)
    if client == "cursor":
        block = "---\ndescription: Team standards and decisions from Meko\nalwaysApply: true\n---\n\n" + block
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        text = p.read_text()
        if "Team context lives in Meko" in text:
            aid = agent_id(client, root.resolve().name)
            if aid not in text:  # AGENTS.md is shared by Codex and OpenCode
                p.write_text(text.rstrip() + f"\n\nWhen running as {client}, use agent_id `{aid}` instead.\n")
                written.append(str(p))
            return
        block = text.rstrip() + "\n\n" + block
    p.write_text(block)
    written.append(str(p))


def _manual(root: Path, client: str, written: list[str]) -> None:
    """Same MCP entries the official installer writes (format from docs.mekodata.ai)."""
    headers = {"User-Agent": UA, "Authorization": "Bearer ${MEKO_API_KEY}"}
    if client == "claude-code":
        p, d = root / ".mcp.json", {"mcpServers": {"meko": {"type": "http", "url": MEKO_URL, "headers": headers}}}
    elif client == "cursor":
        p, d = root / ".cursor/mcp.json", {"mcpServers": {"meko": {"url": MEKO_URL, "headers": headers}}}
    elif client == "opencode":
        p, d = root / "opencode.json", {"$schema": "https://opencode.ai/config.json",
                                         "mcp": {"meko": {"type": "remote", "url": MEKO_URL, "headers": headers}}}
    else:  # codex: user scope only, key from the environment
        p = Path(os.path.expanduser("~/.codex/config.toml"))
        p.parent.mkdir(parents=True, exist_ok=True)
        text = p.read_text() if p.exists() else ""
        if "[mcp_servers.meko]" not in text:
            p.write_text(text + f'\n[mcp_servers.meko]\nurl = "{MEKO_URL}"\nbearer_token_env_var = "MEKO_API_KEY"\n'
                                f'http_headers = {{ "User-Agent" = "{UA}" }}\n')
            written.append(str(p))
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n")
    written.append(str(p))


def connect(clients: list[str], repo_dir: str, datapack: str, manual: bool = False, api_key: str | None = None) -> dict:
    root = Path(repo_dir)
    written: list[str] = []
    bad = [c for c in clients if c not in CLIENTS]
    if bad:
        raise ValueError(f"unknown client(s) {bad}; use {', '.join(CLIENTS)}")
    out = {"installer": None, "written": written}
    if manual:
        for c in clients:
            _manual(root, c, written)
    else:
        npx = shutil.which("npx") or shutil.which("meko-mcp")
        if not npx:
            raise RuntimeError("Node.js 20.18+ is needed for Meko's installer; or use --manual")
        cmd = ([npx, "-y", "@yugabytedb/meko-mcp@latest"] if npx.endswith("npx") else [npx]) + [
            "--url", MEKO_URL, "--client", ",".join(clients), "--scope", "project",
            "--skip-skills", "--no-statusline", "--yes"]
        key = api_key or os.getenv("MEKO_API_KEY", "")
        if key:
            cmd += ["--api-key", key]
        res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=600)
        log = re.sub(r"\x1b\[[0-9;]*m", "", res.stdout + res.stderr).replace(key, "***") if key else res.stdout + res.stderr
        out["installer"] = {"exit": res.returncode, "checks": [l.strip() for l in log.splitlines() if l.strip().startswith(("✓", "✗"))]}
    dp_id = datapack_uuid(datapack)
    out["datapack_id"] = dp_id
    for c in clients:
        _put_rules(root, c, datapack, written, dp_id)
    return out


def _verify_cursor(cwd: str) -> str:
    """Cursor's CLI is `agent` (older installs: `cursor-agent`); `agent mcp list` shows each server's state."""
    exe = shutil.which("agent") or shutil.which("cursor-agent")
    if not exe:
        return "Cursor CLI not installed (validated by Meko's installer)"
    r = subprocess.run([exe, "mcp", "list"], capture_output=True, text=True, timeout=120, cwd=cwd)
    text = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
    line = next((ln.strip() for ln in text.splitlines() if re.match(r"\s*meko\b", ln, re.I)), "")
    return f"listed: {line}" if line else f"NOT connected: {text.strip()[-200:]}"


def verify(clients: list[str], cwd: str = ".") -> dict:
    """Ask each real tool, through its own CLI, whether Meko is registered and reachable."""
    cmds = {"claude-code": (["claude", "mcp", "list"], r"meko:.*Connected"),
            "codex": (["codex", "mcp", "list"], r"^meko\s+https://mcp\.mekodata\.ai/mcp.*enabled"),
            "opencode": (["opencode", "mcp", "list"], r"meko connected")}
    out = {}
    for c in clients:
        if c == "cursor":
            out[c] = _verify_cursor(cwd)
            continue
        if c not in cmds:
            out[c] = "no CLI to query (validated by Meko's installer)"
            continue
        cmd, ok = cmds[c]
        if not shutil.which(cmd[0]):
            out[c] = f"{cmd[0]} not installed"
            continue
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=cwd)
        text = re.sub(r"\x1b\[[0-9;]*m", "", r.stdout + r.stderr)
        out[c] = "connected" if re.search(ok, text, re.M) else f"NOT connected: {text.strip()[-200:]}"
    return out
