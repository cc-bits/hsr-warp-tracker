"""Read a data_2 binary cache and request HSR's paginated JSON logs."""
import re
import time
from urllib.parse import parse_qs, urlsplit

import requests


class WarpImportError(Exception):
    """An expected import failure safe to show in the UI."""


# Printable ASCII URLs often appear inside Chromium's binary cache.
URL_PATTERN = re.compile(rb"https://[^\x00-\x20<>\"'\\]+")


def extract_gacha_url(contents: bytes) -> str:
    candidates = []
    for match in URL_PATTERN.finditer(contents):
        url = (match.group().decode("ascii", errors="ignore")
               .replace("&amp;", "&").replace("&#38;", "&"))
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        if (
            parts.scheme == "https"
            and ("getGachaLog" in parts.path or "getLdGachaLog" in parts.path)
            and query.get("authkey")
            and (query.get("game_biz") or query.get("region"))
        ):
            candidates.append(url)

    if not candidates:
        raise WarpImportError(
            "No warp-history URL found. Open Warp History in HSR, "
            "then upload a fresh data_2 cache file."
        )
    return candidates[-1]


def fetch_warps(url: str, get=None, pause=time.sleep) -> list[dict]:
    """Fetch every available page for each supported warp type."""
    query = parse_qs(urlsplit(url).query)
    allowed = (
        "authkey", "authkey_ver", "sign_type", "lang", "game_biz",
        "region", "gacha_id", "auth_appid", "timestamp",
    )
    params = {name: query[name][-1] for name in allowed if query.get(name)}
    if not params.get("authkey"):
        raise WarpImportError("Warp URL has no authkey.")

    biz = params.get("game_biz", "")
    region = params.get("region", "")
    if biz == "hkrpg_global" or (not biz and region.startswith("os_")):
        base = "https://public-operation-hkrpg-sg.hoyoverse.com"
    elif biz == "hkrpg_cn" or (not biz and region.startswith("prod_")):
        base = "https://public-operation-hkrpg.mihoyo.com"
    else:
        raise WarpImportError("Unrecognized HSR region.")

    params.setdefault("authkey_ver", "1")
    params.setdefault("lang", "en-us")
    get = get or requests.get
    all_records = []
    pools = (
        ("11", "getGachaLog"), ("12", "getGachaLog"),
        ("1", "getGachaLog"), ("2", "getGachaLog"),
        ("21", "getLdGachaLog"), ("22", "getLdGachaLog"),
    )

    for warp_type, endpoint in pools:
        api = f"{base}/common/gacha_record/api/{endpoint}"
        end_id = "0"
        for page in range(1, 251):
            try:
                response = get(
                    api,
                    params={**params, "gacha_type": warp_type,
                            "page": page, "size": 20, "end_id": end_id},
                    timeout=20,
                    allow_redirects=False,
                )
            except requests.RequestException:
                # Do not reveal an exception containing an authkey URL.
                raise WarpImportError("Could not reach HSR's API.") from None
            if response.status_code != 200:
                raise WarpImportError(
                    f"HSR API returned HTTP {response.status_code}."
                )
            try:
                payload = response.json()
            except ValueError:
                raise WarpImportError("HSR API returned invalid JSON.") from None
            if str(payload.get("retcode")) != "0":
                raise WarpImportError(
                    "HSR refused the request. The authkey may have expired."
                )
            batch = (payload.get("data") or {}).get("list") or []
            if not isinstance(batch, list):
                raise WarpImportError("Unexpected API record format.")
            if not batch:
                break
            all_records.extend(batch)
            if len(batch) < 20:
                break
            new_end_id = str(batch[-1].get("id", ""))
            if not new_end_id or new_end_id == end_id:
                raise WarpImportError("API pagination repeated an ID.")
            end_id = new_end_id
            pause(0.5)
        else:
            raise WarpImportError("API pagination safety limit reached.")

    if not all_records:
        raise WarpImportError("The API returned no warp records.")
    return all_records
