from datetime import datetime

from app.logging import get_logger

log = get_logger(__name__)


def stamp(event: dict) -> dict:
    event["at"] = datetime.utcnow().isoformat()
    log.info("audit_event", kind=event.get("kind"))
    return event
