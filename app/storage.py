"""The JSON archive is the source of truth for HSR warp history."""
import json
import os
from pathlib import Path


FIELDS = ("id", "uid", "gacha_type", "name", "rank_type", "time", "item_type")


def archive_path():
    return Path(os.getenv("WARP_DATA_PATH", "/data/warps.json"))


def load_history(path=None):
    path = Path(path) if path is not None else archive_path()
    if not path.exists():
        return {"accounts": {}}
    with path.open(encoding="utf-8") as stream:
        history = json.load(stream)
    if not isinstance(history, dict) or not isinstance(
        history.get("accounts"), dict
    ):
        raise ValueError("Existing JSON archive has invalid structure.")
    return history


def merge_warps(records, path=None):
    if not records:
        raise ValueError("No warp records provided.")
    path = Path(path) if path is not None else archive_path()

    uids = {str(record.get("uid", "")) for record in records}
    if len(uids) != 1 or not next(iter(uids)):
        raise ValueError("Missing or mixed account UIDs.")
    uid = next(iter(uids))
    history = load_history(path)
    account = history["accounts"].setdefault(uid, {"records": []})
    existing = {str(record["id"]): record for record in account["records"]}
    added = 0
    for record in records:
        record_id = str(record.get("id", ""))
        if not record_id:
            raise ValueError("Warp record is missing an ID.")
        if record_id not in existing:
            existing[record_id] = {
                field: str(record.get(field, "")) for field in FIELDS
            }
            added += 1

    account["records"] = sorted(
        existing.values(), key=lambda r: (r.get("time", ""), r["id"])
    )
    total = sum(len(a["records"]) for a in history["accounts"].values())
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(history, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    return {"uid": uid, "total_warps": total, "new_warps": added}
