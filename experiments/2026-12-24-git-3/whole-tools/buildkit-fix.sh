#!/bin/bash
# Existing tool: none found (searched GitHub and the web for a test of BuildKit with another default hash, 2026-12-24)
# A proposed repair of BuildKit against the master it starts from, both built from source: ./buildkit-fix.sh   Needs Docker with buildx and the network.
set -euo pipefail
. "$(dirname "$0")/image.sh"
fix=8d4f3fef6bd63b35dda04312241346682e770f36
master=7cbc3e4490e7c2af6ec2d98ed549790687fa11fa
url=https://github.com/octocat/Hello-World.git
for x in "fix $fix" "master $master"; do
  set -- $x
  echo "::group::build of $1"
  docker buildx build --progress=plain --load -t "bk-src-$1" --build-arg BUILDKIT_CONTEXT_KEEP_GIT_DIR=1 "https://github.com/moby/buildkit.git#$2" 2>&1 | tail -40
  echo "::endgroup::"
  echo "VERSIONS buildkit-fix | $1, wanted $2 | $(docker run --rm --entrypoint buildkitd "bk-src-$1" --version) | $(docker run --rm --entrypoint git "bk-src-$1" --version)"
done
image fix-plain bk-src-fix root "" ""
image fix-new bk-src-fix root sha256 ""
image master-new bk-src-master root sha256 ""
mkdir "$work/add"; printf 'FROM scratch\nADD %s /x\n' "$url" > "$work/add/Dockerfile"

show() {   # arm, way, exit code, log, a file that must be there
  local said there=no; said=$(grep -m1 -oE '(fatal|error): .*' "$4" || true); [ -f "$5" ] && there=yes
  echo "RESULT buildkit-fix | $1 | $2 | exit $3 | README there: $there | ${said:0:160}"
}
start() {   # container, image, volume
  docker run -d --privileged --name "$1" -v "$3:/var/lib/buildkit" "$2" >/dev/null
  docker buildx create --name "b-$1" --driver remote "docker-container://$1" >/dev/null
  docker buildx inspect --bootstrap "b-$1" >/dev/null
  echo "FORMAT buildkit-fix | $1 | a plain git init in the container gives $(docker exec "$1" sh -c 'git init -q /tmp/t 2>/dev/null; git -C /tmp/t rev-parse --show-object-format')"
}
kept() { echo "CHECK buildkit-fix | $1 | SHA-256 repositories in the cache: $(docker exec "$2" sh -c 'find /var/lib/buildkit -name config -type f -exec grep -li "objectformat = sha256" {} + 2>/dev/null | wc -l')"; }
try() {   # arm, container
  local rc=0
  docker buildx build --builder "b-$2" --no-cache --progress=plain -o "type=local,dest=$work/$1-add" "$work/add" > "$work/$1-add.log" 2>&1 || rc=$?
  show "$1" "ADD <git url>" $rc "$work/$1-add.log" "$work/$1-add/x/README"
  rc=0; printf 'FROM scratch\nCOPY README /README\n' | docker buildx build --builder "b-$2" --no-cache --progress=plain -o "type=local,dest=$work/$1-url" -f - "$url" > "$work/$1-url.log" 2>&1 || rc=$?
  show "$1" "docker buildx build <git url>" $rc "$work/$1-url.log" "$work/$1-url/README"
  echo "::group::logs of $1"; cat "$work/$1-add.log" "$work/$1-url.log"; echo "::endgroup::"
}
start c-fix-plain fix-plain v1;  try fix-unchanged c-fix-plain
start c-fix-new fix-new v2;      try fix-new-default c-fix-new;       kept fix-new-default c-fix-new
start c-master master-new v3;    try master-new-default c-master;     kept master-new-default c-master
docker stop -t 30 c-master >/dev/null
start c-fix-old fix-new v3;      kept fix-on-the-old-cache c-fix-old; try fix-on-the-old-cache c-fix-old
docker buildx prune --builder b-c-fix-old --all --force | tail -1
kept fix-after-prune c-fix-old;  try fix-after-prune c-fix-old
