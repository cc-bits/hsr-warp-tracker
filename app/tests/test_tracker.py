"""Tests use synthetic data, with no live HSR API calls or real authkeys."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import app
from hsr_import import WarpImportError, extract_gacha_url, fetch_warps
from storage import load_history, merge_warps

URL = (
    "https://example.invalid/common/gacha_record/api/getGachaLog"
    "?authkey=TEST%2BKEY&game_biz=hkrpg_global&region=os_usa"
)


def record(number):
    return {"id": str(number), "uid": "999000001", "gacha_type": "11",
            "name": "Test item", "rank_type": "4",
            "time": "2026-01-01 10:00:00", "item_type": "Character"}


class FakeRedis:
    def __init__(self):
        self.values = {}

    def ping(self):
        return True

    def hset(self, key, mapping):
        self.values.update({k: str(v) for k, v in mapping.items()})

    def hgetall(self, key):
        return self.values.copy()


class TrackerTests(unittest.TestCase):
    def test_extract_from_binary_cache(self):
        sample = b"\x00before1/0/" + URL.encode() + b"\x00after"
        self.assertEqual(extract_gacha_url(sample), URL)
        with self.assertRaises(WarpImportError):
            extract_gacha_url(b"no warp-history link")

    def test_json_merge_deduplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "warps.json"
            first = merge_warps([record(1), record(2)], path)
            second = merge_warps([record(2), record(3)], path)
            self.assertEqual(first["new_warps"], 2)
            self.assertEqual(second["new_warps"], 1)
            self.assertEqual(second["total_warps"], 3)
            self.assertEqual(
                len(load_history(path)["accounts"]["999000001"]["records"]), 3
            )

    def test_api_fetches_multiple_json_pages(self):
        called = []

        def fake_get(url, params, timeout, allow_redirects):
            called.append((url, params.copy()))
            if params["gacha_type"] == "11" and params["page"] == 1:
                batch = [record(i) for i in range(1, 21)]
            elif params["gacha_type"] == "11" and params["page"] == 2:
                self.assertEqual(params["end_id"], "20")
                batch = [record(21)]
            else:
                batch = []

            class Response:
                status_code = 200

                def json(self):
                    return {"retcode": 0, "data": {"list": batch}}

            return Response()

        results = fetch_warps(URL, get=fake_get, pause=lambda _: None)
        self.assertEqual(len(results), 21)
        self.assertEqual(len(called), 7)
        self.assertTrue(any("getLdGachaLog" in url for url, _ in called))

    def test_upload_endpoint_updates_redis_and_json(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.dict(os.environ, {
                "WARP_DATA_PATH": str(Path(folder) / "warps.json")
            }):
                with patch("app.redis_client", FakeRedis()):
                    with patch("app.fetch_warps", return_value=[record(1), record(2)]):
                        client = app.test_client()
                        for expected in (2, 0):
                            response = client.post("/import", data={
                                "file": (io.BytesIO(URL.encode()), "data_2")
                            })
                            self.assertEqual(response.status_code, 200)
                            self.assertEqual(response.json["new_warps"], expected)
                        self.assertEqual(
                            client.get("/api/stats").json["total_warps"], 2
                        )
                        self.assertEqual(
                            len(client.get("/api/warps").json["recent"]), 2
                        )


if __name__ == "__main__":
    unittest.main()
