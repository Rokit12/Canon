# Acme engineering security policy (org-wide, mandatory)
Owner: AppSec (sam@acme). These rules apply to every repository and cannot be waived by a team.

## SEC-001: Secrets come from the secret manager, never literals
API keys, tokens and passwords are read at runtime with `app.secrets.get(name)`. Never commit a literal key (for example `sk_live_...` or `AKIA...`) in source code, tests or config.
Check: no live key patterns in added code.

## SEC-002: TLS verification is never disabled
Outbound HTTPS clients keep certificate verification on. Never pass `verify=False` to httpx or requests, even for "internal" or "slow" partners; fix the CA bundle instead.
Check: no `verify=False` in added code.
