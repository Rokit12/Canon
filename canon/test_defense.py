"""Defense / post-quantum profile: CNSA 2.0 rules as governed org policy, CBOM, offline deployment, Meko roles."""
import json

import pytest

from mekokit import Settings

from .cbom import scan, to_cyclonedx
from .drift import scan as drift_scan
from .enterprise import build, offline_problems
from .governance import ORG, GovernanceError, load_org

CORPUS = ORG / "repos-defense"


def settings(tmp, **kw):
    s = Settings()
    s.meko_mode, s.meko_api_key, s.anthropic_api_key, s.data_dir = "local", "", "", str(tmp)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("CANON_ORG", "defense-pqc")
    a = build(settings(tmp_path))
    a.run("setup")
    return a


def test_cnsa2_rules_are_mandatory_org_policy(app):
    eff = app.gov.effective("secure-messaging")
    for rid in ("PQC-001", "PQC-002", "PQC-003", "PQC-004", "SEC-002"):
        assert eff[rid]["enforcement"] == "mandatory" and eff[rid]["level"] == "org"
    assert "PQC-010" in eff and "FW-001" not in eff                      # comms team rule, not firmware's
    assert "FW-001" in app.gov.effective("firmware-updater")


def test_review_blocks_quantum_vulnerable_and_weak_parameters(app):
    code = {"app/k.py": "k = rsa.generate_private_key(public_exponent=65537, key_size=4096)\n"
                        "kem = pqc.kem('ML-KEM-768')\nsig = pqc.sign('ML-DSA-87')\nd = hashlib.sha1(b).digest()\n"}
    res = app.gov.review("secure-messaging", "T-1", code, "r")
    assert res["verdict"] == "blocked"
    assert {v["rule"] for v in res["blocking"]} == {"PQC-001", "PQC-002", "PQC-004"}       # ML-DSA-87 passes
    ok = app.gov.review("secure-messaging", "T-2", {"app/k.py": "kem = pqc.kem('ML-KEM-1024')\nd = hashlib.sha384(b).digest()\n"}, "r")
    assert ok["verdict"] == "pass"


def test_only_the_issm_can_waive_a_cnsa_rule_and_it_expires(app):
    with pytest.raises(GovernanceError):
        app.gov.waive("PQC-001", "logistics-api", "comms-lead@program (comms lead)", "interop", 180, "app/tokens.py")
    w = app.gov.waive("PQC-001", "logistics-api", "issm@program (ISSM)", "coalition partner on RSA-3072", 180, "app/tokens.py")
    code = {"app/tokens.py": "k = rsa.generate_private_key(public_exponent=65537, key_size=3072)\n"}
    assert app.gov.review("logistics-api", "T-3", code, "r")["verdict"] == "pass"
    assert app.gov.review("logistics-api", "T-3", code, "r", at="2027-12-31")["verdict"] == "blocked"
    assert w["expires"] < "2027-12-31"


def test_preview_of_a_new_pqc_decision(app):
    sc = app.scopes["gov|claude_code:secure-messaging"]
    case = app.tracer.case("t:pqc", "propose")
    app.gov.propose(sc, case, "PQC-011", "Comms services drop X25519 even in hybrid mode by 2028.", "team:comms", sc.agent_id,
                    r"\bx25519\.")
    p = app.gov.preview("PQC-011", CORPUS, app.amp.fork("preview-PQC-011") if app.amp else None)
    assert p["repos"]["secure-messaging"]["hits"] and p["unaffected"] == ["firmware-updater"]
    assert p["main_ledger_status_after"] == "proposed"


def test_cbom_inventory_finds_quantum_vulnerable_crypto():
    res = scan(CORPUS)
    names = {a["name"]: a for a in res["assets"]}
    assert names["RSA"]["quantum_vulnerable"] and names["ECDSA/ECDH"]["quantum_vulnerable"]
    assert not names["ML-KEM-512/768"]["cnsa2"] and names["LMS/XMSS"]["cnsa2"]
    assert res["summary"]["quantum_vulnerable"] == 3
    bom = to_cyclonedx(res)
    assert bom["bomFormat"] == "CycloneDX" and bom["specVersion"] == "1.6"
    rsa = next(c for c in bom["components"] if c["name"] == "RSA")
    assert rsa["type"] == "cryptographic-asset" and rsa["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"] == 0
    assert rsa["evidence"]["occurrences"][0]["location"] == "logistics-api/app/tokens.py"


def test_drift_finds_rules_files_that_recommend_weak_crypto(tmp_path):
    (tmp_path / "AGENTS.md").write_text("Use RSA-2048 for partner tokens.\nNever use MD5.\nKey exchange: ML-KEM-768.\n")
    extra = {rid: d["contra"] for rid, d in load_org("defense-pqc")["defs"].items() if d.get("contra")}
    found = {(f["kind"], f["rule"]) for f in drift_scan(tmp_path, None, None, extra)}
    assert ("contradiction", "PQC-001") in found and ("contradiction", "PQC-002") in found
    assert ("contradiction", "PQC-004") not in found                     # "Never use MD5" is a negation


def test_offline_deployment_refuses_public_services(tmp_path, monkeypatch):
    org = load_org("defense-pqc")
    monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
    assert offline_problems(settings(tmp_path), org) == []
    bad = offline_problems(settings(tmp_path, meko_mode="cloud", anthropic_api_key="x"), org)
    assert len(bad) == 2 and "mekodata.ai" in bad[0] and "anthropic.com" in bad[1]
    assert offline_problems(settings(tmp_path, meko_mode="cloud", meko_url="https://meko.enclave.local/mcp"), org) == []
    monkeypatch.setenv("CANON_ORG", "defense-pqc")
    with pytest.raises(RuntimeError):
        build(settings(tmp_path, meko_mode="cloud"))


def test_share_plan_gives_meko_roles_and_applies(app):
    plan = app.gov.share_plan()
    role = {(r["email"], r["datapack"]): r["role"] for r in plan}
    agent = "agent-opencode-firmware-updater@program.example"
    assert role[(agent, "canon-program")] == "viewer" and role[(agent, "canon-team-firmware")] == "viewer"
    assert role[(agent, "canon-repo-firmware-updater")] == "contributor"
    assert (agent, "canon-repo-secure-messaging") not in role                    # no access to other teams' repos
    assert role[("issm@program.example", "canon-program")] == "maintainer"
    done = app.gov.apply_share_plan(plan[:3])
    assert all(r["result"] == "invited" for r in done)


def test_dashboard_scenario_is_acme_only(app):
    with pytest.raises(RuntimeError):
        app.run("propose")
