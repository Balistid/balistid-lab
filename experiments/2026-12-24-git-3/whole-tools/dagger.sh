#!/bin/bash
# Existing tool: none found (searched GitHub and the web for a test of Dagger with another default hash, 2026-12-24)
# A whole Dagger that reads the files of octocat/Hello-World through its git: ./dagger.sh   Needs Docker and the network.
set -eu
. "$(dirname "$0")/image.sh"
base=registry.dagger.io/engine:v1.0.0@sha256:9d95178c4495e08fa68a55cab610ff35a855cca13a19c3a77f3628c2ceb96da9
curl -fsSL -o "$work/dagger.tar.gz" https://dl.dagger.io/dagger/releases/1.0.0/dagger_v1.0.0_linux_amd64.tar.gz
echo "c904337c5b2bb118dfbb56531a36e927bc32310211a13550c2c23bcb2de7db9d  $work/dagger.tar.gz" | sha256sum -c --quiet
tar -xzf "$work/dagger.tar.gz" -C "$work" dagger
export DO_NOT_TRACK=1 DAGGER_NO_NAG=1 NO_COLOR=1
seen() { image "$1-quiet" "$base" root "$2" "$3"; printf 'FROM %s-quiet\nRUN sed -i '"'"'s#^exec #echo "${GIT_DEFAULT_HASH:-not set} | $*" >> /tmp/git-calls; exec #'"'"' /usr/bin/git\n' "$1" | docker build -q -t "$1" - >/dev/null; }
seen dg-plain "" ""
seen dg-new sha256 ""
seen dg-inside sha256 sha1
arm() {   # name, image, client variable or -, then options of docker run
  local name=$1 image=$2 client=$3 rc=0 said; shift 3
  docker run -d --privileged --name "dg-$name" "$@" "$image" >/dev/null
  [ "$name" != config-in-container ] || docker exec "dg-$name" sh -c '/opt/real-git/git config --global init.defaultObjectFormat sha1; /opt/real-git/git config --system init.defaultObjectFormat sha1'
  echo "FORMAT dagger | $name | a plain git init in the container gives $(docker exec "dg-$name" sh -c 'git init -q /tmp/t 2>/dev/null; git -C /tmp/t rev-parse --show-object-format')"
  docker exec "dg-$name" rm -f /tmp/git-calls
  [ "$client" = - ] && client=NOTHING=1
  env "$client" "_EXPERIMENTAL_DAGGER_RUNNER_HOST=docker-container://dg-$name" timeout 300 "$work/dagger" query --progress=plain > "$work/$name.log" 2>&1 <<'Q' || rc=$?
{ git(url: "https://github.com/octocat/Hello-World") { branch(name: "master") { tree { entries } } } }
Q
  said=$(grep -m1 -oE 'fatal: .*' "$work/$name.log" || true)
  echo "RESULT dagger | $name | exit $rc | README there: $(grep -q '"README"' "$work/$name.log" && echo yes || echo no) | ${said:0:160}"
  echo "CALLS dagger | $name | $(docker exec "dg-$name" cat /tmp/git-calls 2>/dev/null | grep -E ' (init|fetch) ?' | sed -E 's/-c [^ ]+ //g; s#--git-dir [^ ]+ ##' | cut -c1-150 | head -4 | tr '\n' ';')"
  echo "::group::log of $name"; tail -60 "$work/$name.log"; echo "::endgroup::"
  docker stop -t 5 "dg-$name" >/dev/null
}
arm unchanged dg-plain -
arm new-default dg-new -
arm sha1-inside-the-wrapper dg-inside -
arm sha1-at-the-client dg-new GIT_DEFAULT_HASH=sha1
arm sha1-in-the-container dg-new - -e GIT_DEFAULT_HASH=sha1
arm config-in-container dg-new -
echo "VERSIONS dagger | $("$work/dagger" version) | $(docker run --rm --entrypoint git dg-plain-quiet --version)"
