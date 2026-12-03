target "docker-metadata-action" {}

variable "APP" {
  default = "toolbox"
}

variable "VERSION" {
  // renovate: datasource=github-releases depName=cli/cli
  default = "2.105.0"
}

variable "SOURCE" {
  default = "https://github.com/cli/cli"
}

variable "BATS_VERSION" {
  // renovate: datasource=github-tags depName=bats-core/bats-core
  default = "v1.13.0@3bca150ec86275d6d9d5a4fd7d48ab8b6c6f3d87"
}

variable "BUN_VERSION" {
  // renovate: datasource=npm depName=bun
  default = "1.4.5"
}

variable "KUBECTL_VERSION" {
  // renovate: datasource=github-releases depName=kubernetes/kubernetes
  default = "1.37.2"
}

variable "JUST_VERSION" {
  // renovate: datasource=github-releases depName=casey/just
  default = "1.59.0"
}

variable "MISE_VERSION" {
  // renovate: datasource=github-releases depName=jdx/mise versioning=loose
  default = "2026.11.16"
}

variable "YQ_VERSION" {
  // renovate: datasource=github-releases depName=mikefarah/yq
  default = "4.54.3"
}

group "default" {
  targets = ["image-local"]
}

target "image" {
  inherits = ["docker-metadata-action"]
  args = {
    BATS_VERSION    = "${BATS_VERSION}"
    BUN_VERSION     = "${BUN_VERSION}"
    GH_VERSION      = "${VERSION}"
    JUST_VERSION    = "${JUST_VERSION}"
    KUBECTL_VERSION = "${KUBECTL_VERSION}"
    MISE_VERSION    = "${MISE_VERSION}"
    YQ_VERSION      = "${YQ_VERSION}"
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
