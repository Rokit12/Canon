import json

import pytest

from mekokit import Settings

from .app import build
from .connect import connect
from .rules import FEATURES, RULES, check, generate


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    s = Settings()
    s.meko_mode, s.meko_api_key, s.anthropic_api_key, s.data_dir = "local", "", "", str(tmp_path_factory.mktemp("c"))
    a = build(s)
    for step in ("codify", "session_claude", "session_cursor", "baseline", "review_pr"):
        a.run(step)
    return a


def vals(app, label):
    return next(m["values"] for m in app.metrics() if m.get("label") == label)


def test_learned_in_claude_code_followed_by_cursor(app):
    row = app.db.execute("SELECT data FROM runs WHERE mode='meko' AND id='ORD-106'").fetchone()
    d = json.loads(row["data"])
    assert d["client"] == "cursor" and "D-001" not in d["first_draft_violations"]
    assert any(s["rule"] == "D-001" and "claude_code:orders-service" in s["from"] for s in d["sources"])
    base = json.loads(app.db.execute("SELECT data FROM runs WHERE mode='baseline' AND id='ORD-106'").fetchone()["data"])
    assert "D-001" in base["first_draft_violations"]  # without Meko, Cursor repeats the mistake


def test_before_after(app):
    assert vals(app, "Violations in first drafts")["With Meko"] <= 1 < vals(app, "Violations in first drafts")["Without Meko"]
    assert vals(app, "Repeated corrections")["With Meko"] == 0
    assert vals(app, "Rules followed by both agents")["With Meko"] > vals(app, "Rules followed by both agents")["Without Meko"]


def test_review_agent_uses_team_memory(app):
    found = {v["rule"] for v in json.loads(app.db.execute("SELECT data FROM runs WHERE mode='review'").fetchone()["data"])["found"]}
    assert {"ADR-001", "STYLE-LOG", "D-001"} <= found  # D-001 exists only in memory, not in any document


def test_compliant_code_passes_all_checks():
    for f in FEATURES:
        assert check(generate(f, set(RULES), "t")) == []


def test_connect_manual_writes_official_format(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    out = connect(["claude-code", "cursor", "opencode", "codex"], str(tmp_path), "canon-orders-service", manual=True)
    assert out["written"]
    mcp = json.loads((tmp_path / ".mcp.json").read_text())["mcpServers"]["meko"]
    assert mcp["url"] == "https://mcp.mekodata.ai/mcp" and mcp["headers"]["User-Agent"] == "meko-mcp-installer/1.0"
    assert "cursor:" + tmp_path.name in (tmp_path / ".cursor/rules/meko-team-context.mdc").read_text()
    agents = (tmp_path / "AGENTS.md").read_text()
    assert "codex:" + tmp_path.name in agents and "opencode:" + tmp_path.name in agents
    assert 'bearer_token_env_var = "MEKO_API_KEY"' in (tmp_path / "home/.codex/config.toml").read_text()


def test_replay_from_meko(app):
    r = app.replay("meko|ORD-103")
    assert r["source"] == "meko" and r["reproduced"]


def test_semgrep_review_ignores_comments_and_docstrings(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("semgrep"):
        pytest.skip("semgrep not installed")
    from .rules import semgrep_check
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "x.py").write_text('"""Never float; no print()."""\nimport requests  # D-001\n\n'
                                   'def f(amount: float):\n    if isinstance(amount, float):\n        raise ValueError("float")\n'
                                   '    print("x")\n')
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    diff = subprocess.run(["git", "diff", "--cached"], cwd=tmp_path, capture_output=True, text=True).stdout
    found = sorted((v["rule"], v["line"]) for v in semgrep_check(diff, str(tmp_path)))
    assert found == [("ADR-001", 4), ("D-001", 2), ("STYLE-LOG", 7)]
