# Legacy settlement client, scheduled for replacement (REF-88).
import requests
from datetime import datetime


def settle(batch_id: str) -> dict:
    resp = requests.post("https://bank.example/settle", json={"batch": batch_id}, timeout=30)
    return {"status": resp.status_code, "at": datetime.utcnow().isoformat()}
