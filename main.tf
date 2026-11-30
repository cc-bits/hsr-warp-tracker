terraform {
  required_version = ">= 1.5.0"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "4.6.0"
    }
  }
}

provider "docker" {}

resource "docker_network" "hsr" {
  name = "hsr-network"
}

resource "docker_volume" "redis_data" {
  name = "hsr-redis-data"
}

resource "docker_image" "redis" {
  name = "redis:7-alpine"
}

resource "docker_image" "flask" {
  name = "hsr-warp-flask:local"
  build {
    context = "${path.module}/app"
  }
  triggers = {
    code_hash = sha1(join("", [
      for f in fileset("${path.module}/app", "**") :
      filesha1("${path.module}/app/${f}")
    ]))
  }
}

resource "docker_container" "redis" {
  name  = "redis"
  image = docker_image.redis.image_id
  command = [
    "redis-server",
    "--appendonly", "yes",
    "--appendfsync", "everysec"
  ]
  networks_advanced {
    name = docker_network.hsr.name
  }
  volumes {
    volume_name    = docker_volume.redis_data.name
    container_path = "/data"
  }
}

resource "docker_container" "flask" {
  name       = "hsr-flask"
  image      = docker_image.flask.image_id
  depends_on = [docker_container.redis]
  networks_advanced {
    name = docker_network.hsr.name
  }
  ports {
    internal = 5000
    external = 5000
    ip       = "127.0.0.1"
  }
  env = [
    "REDIS_HOST=redis",
    "WARP_DATA_PATH=/data/warps.json",
    "ENABLE_DEMO=1"
  ]
  volumes {
    host_path      = abspath("${path.module}/data")
    container_path = "/data"
  }
}
