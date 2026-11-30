
#!/usr/bin/env bash
set -euo pipefail

url='http://127.0.0.1:5000/health'

for attempt in $(seq 1 45); do
  if curl --fail --silent --show-error --max-time 3 "$url" >/dev/null 2>&1; then
    echo 'Flask and Redis are responding to HTTP health checks.'
    curl --fail --silent --show-error "$url"
    echo
    exit 0
  fi

  echo "Waiting for application health ($attempt/45)..."
  sleep 2
done

echo 'Application health check timed out.' >&2

docker logs --tail 80 hsr-flask >&2 || true
docker logs --tail 80 redis >&2 || true

exit 1
