"""Held-out relevance probes: each asked as the agents ask today (keywords) and as a plain question.
They are never used to choose fixes in the self-learning loop (mekokit/learning.py)."""
from mekokit.learning import Probe

DP = "canon-orders-service"
# datapacks whose real agent searches the self-learning loop works through
LEARN_DPS = ['canon-orders-service']
PROBES = [
    Probe('How should money amounts like refunds be stored in the orders service?', 'money amount refund discount price Decimal float', DP, 'ADR-001|Decimal'),
    Probe('What format should API error responses use?', 'errors not found problem response', DP, 'ADR-002|7807|problem\\+json'),
    Probe('How should code access the database?', 'database query repository SQL', DP, 'ADR-003|repositor'),
    Probe('How do we generate new identifiers for records?', 'new identifier id uuid', DP, 'ADR-004|UUIDv7|new_id'),
    Probe('Which logging library should application code use?', 'logging print log', DP, 'structlog'),
    Probe('How should list endpoints paginate their results?', 'pagination list collection offset cursor', DP, 'cursor'),
    Probe('Which HTTP client should we use for outbound calls?', 'outbound HTTP call webhook requests httpx timeout', DP, 'httpx|D-001'),
    Probe('What must every new endpoint ship with?', 'testing endpoint pytest test', DP, 'pytest'),
]
