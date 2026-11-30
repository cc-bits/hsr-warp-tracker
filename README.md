# HSR Warp Tracker

A local-first Honkai: Star Rail warp-history tracker built with Flask, Redis, Docker, and Terraform.

## Table of Contents

- [About](#about)
- [Getting Started](#getting-started)
- [Usage](#usage)
- [Technologies](#technologies)

## About

HSR Warp Tracker imports Honkai: Star Rail warp history from a locally uploaded `data_2` cache file. It extracts a temporary gacha-history URL, requests available paginated JSON records, deduplicates them, and saves the results to `data/warps.json`. The archive is retained between imports so older records aren't overwritten by newer API responses.

The application runs as two Terraform-managed Docker containers on one custom Docker network: Flask provides the dashboard and importer, while Redis stores the last successful import, total archived warps, and number of new warps in the latest import. Redis uses append-only persistence and a named volume; the JSON archive uses a bind mount.

## Getting Started

These steps run the project locally in WSL2 Ubuntu with Docker Desktop integration. The same workflow can be used on a Linux host with Docker installed.

### Prerequisites

- Docker Desktop with WSL2 integration (or Docker Engine on Linux)
- Terraform 1.5+
- Git, `curl`, and `jq`

### Installing

1. Clone the repository:

   ```bash
   git clone https://github.com/cc-bits/hsr-warp-tracker.git
   cd hsr-warp-tracker
   ```

2. Initialize, format, and validate the Terraform configuration:

   ```bash
   mkdir -p data
   terraform init
   terraform fmt
   terraform validate
   terraform plan
   ```

3. Start the services:

   ```bash
   terraform apply
   docker ps
   docker network inspect hsr-network
   ```

4. Verify that Flask can reach Redis:

   ```bash
   curl http://127.0.0.1:5000/health
   ```

   Expected result: `{"redis":"connected","status":"ok"}`.

5. Open the dashboard at http://127.0.0.1:5000.

## Usage

**Import real history:** Open Warp History in Honkai: Star Rail, locate the game's `StarRail_Data/webCaches/.../Cache/Cache_Data/data_2` file, and upload it through the dashboard. Cache locations vary by version. The temporary history key can expire, so a fresh cache file may be necessary.

**Try the synthetic demo:** With local demo mode enabled, import sample records without exposing an account or authentication key:

```bash
curl -s -X POST http://127.0.0.1:5000/demo-import | jq
curl -s http://127.0.0.1:5000/api/stats | jq
```

Import the sample records again to confirm duplicates are not counted. Run the automated tests:

```bash
./test.sh
```

**Clear stored data without destroying the infrastructure:** To reset the tracker while keeping both Docker containers and the Terraform-managed resources running, stop any active imports and run these commands from the repository root. If you want to retain a copy of your warp history, first back up `data/warps.json` somewhere safe.

```bash
# Remove the saved warp-history archive (Flask will treat it as empty).
rm -f data/warps.json

# Clear only this application's Redis statistics (not the whole Redis database).
docker exec redis redis-cli DEL warp_stats

# Confirm both stores now report empty data.
curl -s http://127.0.0.1:5000/api/warps | jq
curl -s http://127.0.0.1:5000/api/stats | jq
```

After refreshing the dashboard, the total and new warp counts should display `0`, the last import should display `Never`, and the warp list should be empty. This **deletes the stored history and statistics**, but does **not** stop the containers, delete the Redis volume, or require `terraform apply` or `terraform destroy`. New imports can be performed immediately.

**Test persistence:** After importing, note the statistics, remove the Redis container, and let Terraform recreate it:

```bash
curl -s http://127.0.0.1:5000/api/stats | jq
sleep 3
docker rm -f redis
terraform apply
curl -s http://127.0.0.1:5000/api/stats | jq
terraform plan
```

The statistics should survive container replacement, and the final plan should report No changes.

**Clean up:**

```bash
terraform destroy
```

The bind-mounted `data/warps.json` remains on the host after destroying the containers. Do not commit actual `data_2` files, authentication URLs, account records, or Terraform state. This is a local development project, not a public multi-user service.

## Technologies

- [Terraform](https://developer.hashicorp.com/terraform) — Infrastructure as Code
- [Docker](https://www.docker.com/) — Containerization
- [Python](https://www.python.org/) — Application logic
- [Flask](https://flask.palletsprojects.com/) — Web framework
- [Redis](https://redis.io/) — Data persistence
- [JSON](https://www.json.org/) — Warp history storage
