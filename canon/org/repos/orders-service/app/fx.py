from datetime import datetime, timezone


def rate_age(fetched_at: datetime) -> float:
    return (datetime.now(timezone.utc) - fetched_at).total_seconds()
