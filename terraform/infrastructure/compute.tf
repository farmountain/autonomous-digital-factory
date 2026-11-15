# BytePlus B-EXT-1 — infrastructure root: compute (minimal low-uptime witness)

# Pinned deployment-grade image, looked up by name via the verified
# `byteplus_images` data source (name_regex filter).
data "byteplus_images" "witness" {
  name_regex = var.ecs_image_name
  status     = ["available"]
}

resource "byteplus_ecs_instance" "witness_service" {
  image_id           = data.byteplus_images.witness.images[0].image_id
  instance_type      = var.compute_instance_type
  subnet_id          = byteplus_subnet.witness_svc.id
  security_group_ids = [byteplus_security_group.witness_svc.id]

  system_volume_size = 20
  system_volume_type = "ESSD_PL0" # indicative; confirmed at provisioning

  instance_name = "${var.project}-witness"
  # low-uptime: lifecycle chosen so the pilot can be stopped when idle
  # (keeps the pilot within the SGD 50 hard ceiling).
}
