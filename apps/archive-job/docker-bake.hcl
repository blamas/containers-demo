target "docker-metadata-action" {}

variable "APP" {
  default = "archive-job"
}

variable "VERSION" {
  // renovate: datasource=github-releases depName=FiloSottile/age
  default = "1.4.0"
}

variable "SOURCE" {
  default = "https://github.com/FiloSottile/age"
}

group "default" {
  targets = ["image-local"]
}

target "image" {
  inherits = ["docker-metadata-action"]
  args = {
    AGE_VERSION = "${VERSION}"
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
