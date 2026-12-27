# Firmware team standards
Owner: firmware lead.

## FW-001: Verify before install
Every firmware image is verified (LMS/XMSS or ML-DSA-87 signature) before it is written. Signature checks are never skipped, including in field-repair tools.
