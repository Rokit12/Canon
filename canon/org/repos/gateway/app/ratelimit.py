from datetime import datetime


def window_key(client_id: str) -> str:
    return f"{client_id}:{datetime.utcnow():%Y%m%d%H%M}"
