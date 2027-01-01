#!/usr/bin/env bash
# MODULE 8: Supply-chain hygiene. Isolated lab only.
# Does not build or push backdoored images.
set -u

echo "[*] Compose image references (floating tags are a finding)"
# Pinning is a property of the reference itself: only a reference written
# with @sha256: is pinned. A local image's .Digest field is just the digest
# of whatever was pulled and does NOT prove the reference was pinned.
classify_refs() {
  awk '
    /image:/ {
      ref = $2
      if (ref ~ /@sha256:/) print "[pinned]   " ref
      else print "[unpinned] " ref
    }'
}
if [[ -f docker-compose.yml ]]; then
  classify_refs < docker-compose.yml
elif [[ -f /workspace/docker-compose.yml ]]; then
  classify_refs < /workspace/docker-compose.yml
fi

if command -v docker >/dev/null 2>&1; then
  echo "[*] Local images (informational only; a digest here is not pin evidence)"
  docker images --format '{{.Repository}}:{{.Tag}} {{.Digest}}'
fi

echo "[*] Remediation: pin by digest, sign with cosign, scan in CI, allow-list the registry."
echo "[*] Do not push typosquat tags into a shared registry."
