#!/usr/bin/env bash
set -euo pipefail
URL=http://127.0.0.1:5000

echo '[1/6] HTTP -> Flask -> Redis connectivity'
curl -fsS "$URL/health" | jq -e '.status == "ok" and .redis == "connected"'

echo '[2/6] Direct container-name DNS and Redis communication'
docker exec hsr-flask python -c \
  "import redis; assert redis.Redis(host='redis').ping(); print('Redis PING: OK')"

echo '[3/6] Binary parser, mocked JSON pages, JSON deduplication, Flask upload'
docker exec hsr-flask python -m unittest discover -s tests -v

echo '[4/6] Demo import through HTTP'
curl -fsS -X POST "$URL/demo-import" | jq -e '.total_warps >= 3'

echo '[5/6] Reimport adds no duplicates'
curl -fsS -X POST "$URL/demo-import" | jq -e '.new_warps == 0'

echo '[6/6] Verify mounted JSON and Redis hash'
test -s data/warps.json
jq -e '.accounts["999000001"].records | length == 3' data/warps.json
docker exec redis redis-cli HGETALL warp_stats

echo 'ALL TESTS PASSED'
