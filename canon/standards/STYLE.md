# Orders service style guide

## Logging
Use `structlog` via `log = get_logger(__name__)` with key-value events: `log.info("refund_created", order_id=..., amount=...)`. Never use `print()` in application code.

## API conventions
Collection endpoints use cursor pagination: `?cursor=<opaque>&limit=<1..100>` and return `{"items": [...], "next_cursor": ...}`. Do not use `offset` pagination; it skips and duplicates rows under concurrent writes.
Paths are plural nouns (`/orders/{order_id}/refunds`). JSON fields are snake_case.

## Testing
Every new endpoint ships with a pytest test in `tests/` covering the happy path and one error path.
