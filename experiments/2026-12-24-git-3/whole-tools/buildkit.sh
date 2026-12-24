#!/bin/bash
# Existing tool: none found (searched GitHub and the web for a test of BuildKit with another default hash, 2026-12-24)
# Whole BuildKit, not only its git commands: ./buildkit.sh   Needs Docker with buildx and the network. Two builds for each arm.
set -eu
. "$(dirname "$0")/image.sh"
base=moby/buildkit:v0.35.2@sha256:806a47f64ca083ba5729962932a9a5221cce2caf09948e20e671161835091f0c
url=https://github.com/octocat/Hello-World.git
image bk-plain $base root "" ""
image bk-new $base root sha256 ""
image bk-inside $base root sha256 sha1
mkdir "$work/add"; printf 'FROM scratch\nADD %s /x\n' "$url" > "$work/add/Dockerfile"

show() {   # arm, way, exit code, log, a file that must be there
  local said there=no; said=$(grep -m1 -oE '(fatal|error): .*' "$4" || true); [ -f "$5" ] && there=yes
  echo "RESULT buildkit | $1 | $2 | exit $3 | README there: $there | ${said:0:160}"
}
arm() {   # name, image, client variable or -, then options of docker run
  local name=$1 image=$2 client=$3 rc; shift 3
  docker run -d --privileged --name "bk-$name" "$@" "$image" >/dev/null
  [ "$name" != config-in-container ] || docker exec "bk-$name" sh -c '/opt/real-git/git config --global init.defaultObjectFormat sha1; /opt/real-git/git config --system init.defaultObjectFormat sha1'
  docker buildx create --name "b-$name" --driver remote "docker-container://bk-$name" >/dev/null
  docker buildx inspect --bootstrap "b-$name" >/dev/null
  echo "FORMAT buildkit | $name | a plain git init in the container gives $(docker exec "bk-$name" sh -c 'git init -q /tmp/t 2>/dev/null; git -C /tmp/t rev-parse --show-object-format')"
  [ "$client" = - ] && client=NOTHING=1
  rc=0; env "$client" docker buildx build --builder "b-$name" --no-cache --progress=plain -o "type=local,dest=$work/$name-add" "$work/add" > "$work/$name-add.log" 2>&1 || rc=$?
  show "$name" "ADD <git url>" $rc "$work/$name-add.log" "$work/$name-add/x/README"
  rc=0; printf 'FROM scratch\nCOPY README /README\n' | env "$client" docker buildx build --builder "b-$name" --no-cache --progress=plain -o "type=local,dest=$work/$name-url" -f - "$url" > "$work/$name-url.log" 2>&1 || rc=$?
  show "$name" "docker buildx build <git url>" $rc "$work/$name-url.log" "$work/$name-url/README"
  echo "::group::logs of $name"; cat "$work/$name-add.log" "$work/$name-url.log"; echo "::endgroup::"
}
arm unchanged bk-plain -
arm new-default bk-new -
arm sha1-inside-the-wrapper bk-inside -
arm sha1-at-the-client bk-new GIT_DEFAULT_HASH=sha1
arm sha1-in-the-container bk-new - -e GIT_DEFAULT_HASH=sha1
arm config-in-container bk-new -
echo "VERSIONS buildkit | $(docker exec bk-unchanged buildkitd --version) | $(docker exec bk-unchanged git --version) | $(docker buildx version)"
