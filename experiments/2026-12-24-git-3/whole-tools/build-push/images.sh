#!/bin/bash
# Existing tool: none found (searched GitHub and the web for a test of docker/build-push-action with another default hash, 2026-12-24)
# The BuildKit image for one arm of the workflow: ./images.sh DEFAULT   DEFAULT is sha256 or empty
set -euo pipefail
. "$(dirname "$0")/../image.sh"
image localhost:5000/bk-arm moby/buildkit:v0.35.2@sha256:806a47f64ca083ba5729962932a9a5221cce2caf09948e20e671161835091f0c root "$1" ""
docker push -q localhost:5000/bk-arm
