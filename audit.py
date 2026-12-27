from pathlib import Path
import json

AUDIT_LOG = Path(__file__).parent / "audit_log.json"


def write_audit_entry(entry: dict):
    if AUDIT_LOG.exists():
        with open(AUDIT_LOG, "r") as f:
            log = json.load(f)
    else:
        log = []
    log.append(entry)
    with open(AUDIT_LOG, "w") as f:
        json.dump(log, f, indent=2)


def get_log() -> list:
    if not AUDIT_LOG.exists():
        return []
    with open(AUDIT_LOG, "r") as f:
        return json.load(f)


def update_audit_entry(submission_id: str, updates: dict) -> bool:
    log = get_log()
    for entry in log:
        if entry.get("submission_id") == submission_id:
            entry.update(updates)
            with open(AUDIT_LOG, "w") as f:
                json.dump(log, f, indent=2)
            return True
    return False
