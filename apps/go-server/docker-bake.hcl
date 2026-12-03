target "docker-metadata-action" {}

variable "APP" {
  default = "go-server"
}

variable "VERSION" {
  // renovate: datasource=github-releases depName=traefik/whoami
  default = "1.12.0"
}

variable "SOURCE" {
  default = "https://github.com/traefik/whoami"
}

group "default" {
  targets = ["image-local"]
}

target "image" {
  inherits = ["docker-metadata-action"]
  args = {
    WHOAMI_VERSION = "${VERSION}"
  }
  labels = {
    "org.opencontainers.image.source" = "${SOURCE}"
  }
}

target "image-local" {
  inherits = ["image"]
  output = ["type=docker"]
  tags = ["${APP}:${VERSION}"]
}

target "image-all" {
  inherits = ["image"]
  platforms = [
    "linux/amd64"
  ]
}
