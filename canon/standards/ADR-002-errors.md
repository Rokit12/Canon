# ADR-002: Errors are RFC 7807 problem+json
Status: accepted
Decision: API errors are raised as `ProblemError(status, title, detail)` from `app.errors`, which renders `application/problem+json`. Handlers never return ad-hoc dicts like `{"error": ...}`.
Check: no `return {"error"` in route handlers.
