# Qdrant on a small VM with a persistent disk (Cloud Run has no durable disk).
# No public IP; reachable on 6333 only inside the VPC (see network firewall).

variable "name" {
  type = string
}

variable "zone" {
  type = string
}

variable "subnetwork" {
  type = string
}

variable "qdrant_image" {
  type    = string
  default = "qdrant/qdrant:v1.12.4"
}

resource "google_compute_disk" "data" {
  name = "${var.name}-data"
  zone = var.zone
  type = "pd-balanced"
  size = 20
}

resource "google_compute_instance" "this" {
  name         = var.name
  zone         = var.zone
  machine_type = "e2-small"
  tags         = ["qdrant"]

  boot_disk {
    initialize_params {
      image = "cos-cloud/cos-stable"
    }
  }

  attached_disk {
    source      = google_compute_disk.data.id
    device_name = "qdrant-data"
  }

  network_interface {
    subnetwork = var.subnetwork
  }

  metadata = {
    startup-script = <<-EOT
      #!/bin/bash
      set -e
      DEV=/dev/disk/by-id/google-qdrant-data
      blkid "$DEV" || mkfs.ext4 -F "$DEV"
      mkdir -p /mnt/disks/qdrant && mount -o discard,defaults "$DEV" /mnt/disks/qdrant
      docker rm -f qdrant || true
      docker run -d --name qdrant --restart=always -p 6333:6333 \
        -v /mnt/disks/qdrant:/qdrant/storage ${var.qdrant_image}
    EOT
  }
}

output "url" {
  value = "http://${google_compute_instance.this.network_interface[0].network_ip}:6333"
}
