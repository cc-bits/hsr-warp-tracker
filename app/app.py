"""Two-container HSR warp tracker: Flask + Redis + JSON bind mount."""
import os
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request
from redis import Redis
from redis.exceptions import RedisError

from hsr_import import WarpImportError, extract_gacha_url, fetch_warps
from storage import load_history, merge_warps

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=6379,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)

# Fictional data; never use an actual account for public screenshots.
DEMO_RECORDS = [
    {"uid": "999000001", "id": "10001", "gacha_type": "11",
     "name": "Demo 3-star item", "rank_type": "3",
     "time": "2026-01-01 10:00:00", "item_type": "Light Cone"},
    {"uid": "999000001", "id": "10002", "gacha_type": "11",
     "name": "Demo 4-star item", "rank_type": "4",
     "time": "2026-01-01 10:01:00", "item_type": "Character"},
    {"uid": "999000001", "id": "10003", "gacha_type": "11",
     "name": "Demo 5-star item", "rank_type": "5",
     "time": "2026-01-01 10:02:00", "item_type": "Character"},
]


def persist_import(records):
    redis_client.ping()  # Verify the service before changing the JSON archive.
    result = merge_warps(records)
    redis_client.hset("warp_stats", mapping={
        "last_import_at": datetime.now(timezone.utc).isoformat(),
        "total_warps": result["total_warps"],
        "last_import_new": result["new_warps"],
    })
    return result


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    try:
        redis_client.ping()
        return jsonify(status="ok", redis="connected")
    except RedisError:
        return jsonify(status="error", redis="disconnected"), 503


@app.get("/api/stats")
def stats():
    try:
        values = redis_client.hgetall("warp_stats")
        return jsonify(
            last_import_at=values.get("last_import_at"),
            total_warps=int(values.get("total_warps", 0)),
            last_import_new=int(values.get("last_import_new", 0)),
        )
    except RedisError:
        return jsonify(error="Redis unavailable."), 503


@app.get("/api/warps")
def warps():
    try:
        history = load_history()
        records = [r for account in history["accounts"].values()
                   for r in account["records"]]
        records.sort(key=lambda r: (r.get("time", ""), r["id"]), reverse=True)
        return jsonify(recent=records[:30], accounts=len(history["accounts"]))
    except (OSError, ValueError):
        return jsonify(error="Could not read the JSON archive."), 500


@app.post("/import")
def import_data_2():
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        return jsonify(error="Select a data_2 file first."), 400
    try:
        history_url = extract_gacha_url(upload.read())
        return jsonify(persist_import(fetch_warps(history_url)))
    except WarpImportError as exc:
        return jsonify(error=str(exc)), 422
    except ValueError:
        return jsonify(error="Invalid warp records or JSON archive."), 422
    except RedisError:
        return jsonify(error="Redis unavailable."), 503
    except OSError:
        return jsonify(error="Could not save the JSON archive."), 500


@app.post("/demo-import")
def demo_import():
    if os.getenv("ENABLE_DEMO") != "1":
        return jsonify(error="Demo mode disabled."), 404
    try:
        return jsonify(persist_import(DEMO_RECORDS))
    except RedisError:
        return jsonify(error="Redis unavailable."), 503
    except (ValueError, OSError):
        return jsonify(error="Could not save demonstration data."), 500
