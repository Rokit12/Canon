from datetime import datetime, timedelta


def refund_deadline(paid_at: datetime) -> datetime:
    return paid_at + timedelta(days=30)


def is_open(paid_at: datetime) -> bool:
    return datetime.utcnow() < refund_deadline(paid_at)
