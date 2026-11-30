output "tracker_url" {
  value       = "http://127.0.0.1:5000"
  description = "Local HSR warp-tracker dashboard"
}

output "docker_network" {
  value = docker_network.hsr.name
}
