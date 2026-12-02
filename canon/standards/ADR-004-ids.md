# ADR-004: Identifiers are UUIDv7 from app.ids
Status: accepted
Decision: new identifiers come from `app.ids.new_id()` (UUIDv7, time-ordered for index locality). Do not call `uuid.uuid4()` directly.
Check: no `uuid.uuid4()` in application code.
