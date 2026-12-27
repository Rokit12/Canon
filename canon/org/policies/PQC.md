# Program cryptography policy (org-wide, mandatory)
Owners: ISSM and cryptography lead. Applies to every repository of the program. Only org owners may grant an exception.
Basis: NSA CNSA 2.0, FIPS 203/204/205, NIST SP 800-208, NIST IR 8547 (final, Oct 27 2026).

## PQC-001: No quantum-vulnerable public-key cryptography in new code
RSA, ECDSA, ECDH, EdDSA, X25519, finite-field DH and DSA can be broken by a cryptographically relevant quantum computer. NIST IR 8547 deprecates them after 2030 and disallows them after 2035. New code must not generate or use these keys. Existing uses are listed in the cryptographic inventory (`canon cbom`) and migrated by date; interoperability exceptions need a time-boxed waiver from the ISSM.

## PQC-002: Key establishment uses ML-KEM-1024
Use ML-KEM (FIPS 203) at the CNSA 2.0 parameter set ML-KEM-1024. ML-KEM-512 and ML-KEM-768 are below the program's level. During transition, hybrid key exchange (classical + ML-KEM-1024) is allowed only where the classical half is not relied on alone.

## PQC-003: Signatures use ML-DSA-87; firmware may use LMS/XMSS
Use ML-DSA (FIPS 204) at ML-DSA-87. Software and firmware signing may use the stateful hash-based schemes LMS or XMSS (NIST SP 800-208). ML-DSA-44 and ML-DSA-65 are below the program's level.

## PQC-004: Symmetric and hash strength
AES-256 (never AES-128, never ECB mode) and SHA-384 or SHA-512. MD5 and SHA-1 are not used for any security purpose.

Crypto agility: call sites name an algorithm from `app/crypto/policy.py`, never a literal, so the next transition is a one-line change.
