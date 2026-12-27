"""Cryptographic inventory (CBOM) for post-quantum migration.

US federal agencies must keep an inventory of cryptography that quantum computers could break
(NSM-10, OMB M-23-02, 6 U.S.C. 1526), and NIST IR 8547 (final, Oct 27 2026) deprecates every
quantum-vulnerable public-key algorithm after 2030 and disallows it after 2035. National security
systems move to CNSA 2.0: ML-KEM-1024, ML-DSA-87, AES-256, SHA-384/512, LMS/XMSS for firmware.

`canon cbom --repo <path>` finds cryptographic calls in Python, Go, Java, C/C++, TypeScript and config
files and writes a CycloneDX 1.6-style CBOM: one cryptographic-asset per algorithm, every place it
occurs, whether a quantum computer breaks it, what replaces it, and whether it meets CNSA 2.0.
It is a static pattern scan: it finds what the code names, not keys negotiated at runtime.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import uuid
from pathlib import Path

# name, primitive, regex, quantum_vulnerable, CNSA 2.0 compliant, replacement, NIST status
CATALOG = [
    ("RSA", "pke", r"\b(rsa\.generate_private_key|RSA\.generate|KeyPairGenerator\.getInstance\(\"RSA\"|rsa\.GenerateKey|RSA_generate_key|RSA-?(1024|2048|3072|4096)\b|PKCS1v15|OAEP\()",
     True, False, "ML-KEM-1024 (FIPS 203) for key transport; ML-DSA-87 (FIPS 204) for signatures", "NIST IR 8547: deprecated after 2030, disallowed after 2035"),
    ("ECDSA/ECDH", "signature", r"\b(ec\.generate_private_key|ec\.ECDH\(|ECDSA\(|ecdsa\.|ECC\.generate|elliptic\.P(256|384|521)|secp(256|384)r1|prime256v1|P-(256|384|521)\b)",
     True, False, "ML-DSA-87 (signatures), ML-KEM-1024 (key establishment)", "NIST IR 8547: deprecated after 2030, disallowed after 2035"),
    ("EdDSA/X25519", "signature", r"\b(Ed25519|Ed448|X25519|X448|ed25519\.|x25519\.)",
     True, False, "ML-DSA-87 / ML-KEM-1024 (hybrid X25519+ML-KEM only during transition)", "NIST IR 8547: deprecated after 2030, disallowed after 2035"),
    ("DH/DSA", "key-agree", r"\b(dh\.generate_parameters|DiffieHellman|DHE_|dsa\.generate_private_key|DSA\.generate)\b",
     True, False, "ML-KEM-1024 / ML-DSA-87", "NIST IR 8547: deprecated after 2030, disallowed after 2035"),
    ("ML-KEM-512/768", "kem", r"\b(ML[-_]?KEM[-_]?(512|768)|[Kk]yber(512|768))\b",
     False, False, "ML-KEM-1024 (CNSA 2.0 requires category 5)", "FIPS 203 approved; below CNSA 2.0 level"),
    ("ML-KEM-1024", "kem", r"\b(ML[-_]?KEM[-_]?1024|[Kk]yber1024)\b", False, True, "", "FIPS 203; CNSA 2.0"),
    ("ML-DSA-44/65", "signature", r"\b(ML[-_]?DSA[-_]?(44|65)|[Dd]ilithium[23])\b",
     False, False, "ML-DSA-87 (CNSA 2.0 requires category 5)", "FIPS 204 approved; below CNSA 2.0 level"),
    ("ML-DSA-87", "signature", r"\b(ML[-_]?DSA[-_]?87|[Dd]ilithium5)\b", False, True, "", "FIPS 204; CNSA 2.0"),
    ("SLH-DSA", "signature", r"\b(SLH[-_]?DSA|SPHINCS\+?)", False, False, "ML-DSA-87, or LMS/XMSS for firmware", "FIPS 205 approved; not in CNSA 2.0"),
    ("LMS/XMSS", "signature", r"\b(LMS|XMSS(MT)?)(_|\b)", False, True, "", "SP 800-208; CNSA 2.0 for software and firmware signing"),
    ("MD5/SHA-1", "hash", r"\b(hashlib\.(md5|sha1)\(|hashes\.(MD5|SHA1)\(|MessageDigest\.getInstance\(\"(MD5|SHA-?1)\"|md5\.New|sha1\.New)",
     False, False, "SHA-384 or SHA-512", "SHA-1 retired by NIST (end of 2030); MD5 broken"),
    ("SHA-256", "hash", r"\b(hashlib\.sha256\(|hashes\.SHA256\(|sha256\.New|MessageDigest\.getInstance\(\"SHA-256\")",
     False, False, "SHA-384 or SHA-512 for CNSA 2.0 systems", "FIPS 180-4 approved; CNSA 2.0 asks for SHA-384/512"),
    ("SHA-384/512", "hash", r"\b(hashlib\.(sha384|sha512)\(|hashes\.SHA(384|512)\(|sha512\.New)", False, True, "", "FIPS 180-4; CNSA 2.0"),
    ("AES-128", "ae", r"\b(AES[-_]?128|AES128|aes128)\b", False, False, "AES-256", "FIPS 197; below CNSA 2.0 level"),
    ("AES-ECB", "block-cipher", r"\b(modes\.ECB\(|MODE_ECB|AES/ECB)", False, False, "AES-256-GCM", "ECB leaks patterns: do not use"),
    ("AES-256", "ae", r"\b(AES[-_]?256|AES256|aes256)\b", False, True, "", "FIPS 197; CNSA 2.0"),
    ("TLS disabled", "protocol", r"(verify\s*=\s*False|InsecureSkipVerify:\s*true|CERT_NONE)", False, False, "keep certificate verification on",
     "not a cipher, but it voids every one above"),
]
EXTS = {".py", ".go", ".java", ".kt", ".c", ".cc", ".cpp", ".h", ".rs", ".ts", ".js", ".yaml", ".yml", ".toml", ".conf", ".cfg", ".json", ".tf"}
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}


def _files(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix in EXTS and not (set(p.relative_to(root).parts) & SKIP):
            yield p


def scan(root: str | Path) -> dict:
    root = Path(root)
    found: dict[str, dict] = {}
    for f in _files(root):
        try:
            lines = f.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for n, line in enumerate(lines, 1):
            if line.lstrip().startswith(("#", "//")):
                continue
            for name, prim, rx, qv, cnsa, repl, status in CATALOG:
                if re.search(rx, line):
                    a = found.setdefault(name, {"name": name, "primitive": prim, "quantum_vulnerable": qv, "cnsa2": cnsa,
                                                "replacement": repl, "status": status, "occurrences": []})
                    a["occurrences"].append({"location": str(f.relative_to(root)), "line": n, "code": line.strip()[:160]})
    assets = sorted(found.values(), key=lambda a: (not a["quantum_vulnerable"], a["cnsa2"], a["name"]))
    return {"root": str(root), "assets": assets,
            "summary": {"quantum_vulnerable": sum(len(a["occurrences"]) for a in assets if a["quantum_vulnerable"]),
                        "below_cnsa2": sum(len(a["occurrences"]) for a in assets if not a["cnsa2"]),
                        "cnsa2": sum(len(a["occurrences"]) for a in assets if a["cnsa2"]),
                        "files": len({o["location"] for a in assets for o in a["occurrences"]})}}


def to_cyclonedx(res: dict, name: str = "") -> dict:
    """CycloneDX 1.6 CBOM shape: components of type cryptographic-asset with cryptoProperties and evidence."""
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": f"urn:uuid:{uuid.uuid4()}", "version": 1,
        "metadata": {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                     "component": {"type": "application", "name": name or Path(res["root"]).name},
                     "tools": {"components": [{"type": "application", "name": "canon cbom"}]}},
        "components": [{
            "type": "cryptographic-asset", "bom-ref": f"crypto/{a['name']}", "name": a["name"],
            "cryptoProperties": {"assetType": "algorithm", "algorithmProperties": {
                "primitive": a["primitive"], "nistQuantumSecurityLevel": 0 if a["quantum_vulnerable"] else (5 if a["cnsa2"] else 1)}},
            "properties": [{"name": "canon:quantumVulnerable", "value": str(a["quantum_vulnerable"]).lower()},
                           {"name": "canon:cnsa2", "value": str(a["cnsa2"]).lower()},
                           {"name": "canon:replacement", "value": a["replacement"]},
                           {"name": "canon:status", "value": a["status"]}],
            "evidence": {"occurrences": [{"location": o["location"], "line": o["line"]} for o in a["occurrences"]]},
        } for a in res["assets"]],
    }


def report(res: dict) -> str:
    s = res["summary"]
    out = [f"Cryptographic inventory of {res['root']}: {s['files']} file(s); quantum-vulnerable uses: {s['quantum_vulnerable']}; "
           f"below CNSA 2.0: {s['below_cnsa2']}; CNSA 2.0: {s['cnsa2']}", ""]
    for a in res["assets"]:
        flag = "QUANTUM-VULNERABLE" if a["quantum_vulnerable"] else ("CNSA 2.0" if a["cnsa2"] else "below CNSA 2.0")
        out.append(f"{a['name']:<16} {flag:<19} {len(a['occurrences'])} use(s)  → {a['replacement'] or 'keep'}  [{a['status']}]")
        for o in a["occurrences"][:5]:
            out.append(f"    {o['location']}:{o['line']}  {o['code']}")
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    r = scan(sys.argv[1] if len(sys.argv) > 1 else ".")
    print(report(r)) if "--json" not in sys.argv else print(json.dumps(to_cyclonedx(r), indent=1))
