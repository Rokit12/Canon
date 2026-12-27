# Comms team standards
Owner: comms lead.

## PQC-010: TLS 1.3 only
Services accept TLS 1.3 only, with hybrid or pure ML-KEM-1024 key exchange where the TLS library supports it. Do not set the minimum version to TLS 1.2 or use PROTOCOL_TLSv1_2.
