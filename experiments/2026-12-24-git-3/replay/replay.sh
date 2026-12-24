#!/bin/bash
# Existing tool: none found (searched GitHub and the web for the git commands of CI systems under the Git 3.0 defaults, 2026-12-24)
# Replay the git commands of CI systems and build tools with a git that has the Git 3.0 defaults.
#
#   replay.sh list                    names of all rows
#   replay.sh <tool> [arm...]         one row; default arms: plain env config
#   TARGET=local replay.sh all        every row and arm without the network
#
# Arms:  plain   nothing set, Git 3.0 defaults
#        env     GIT_DEFAULT_HASH=sha1 in the environment of the tool
#        config  git config --global init.defaultObjectFormat sha1
#        fix     --object-format=sha1 added to the tool's own git init (buildkit, dagger)
#        shim    a small git script first in PATH that sets GIT_DEFAULT_HASH=sha1 (buildkit, dagger)
#        today   the installed git with the old defaults: shows that the sequence itself is right
#
# TARGET=github (default) uses https://github.com/octocat/Hello-World.
# TARGET=local uses a small SHA-1 repository made on the spot, no network.
# GIT3   directory of the git with the new defaults, needed: Git's source built with
#        make WITH_BREAKING_CHANGES=YesPlease prefix=$HOME/git3 install   gives $HOME/git3/bin
# OUT    where raw output goes, ./raw when not set.
# MAXNET stops the script after this many git network commands to github.com (counted in $OUT/NETCOUNT).
#
# Only git commands are run, never the tools. URL, commit and paths are filled in; steps that only
# set up credentials are left out. Each function names the source it was copied from.
set -u
[ "${1:-}" = list ] || : "${GIT3:?set it to the bin directory of a git built with WITH_BREAKING_CHANGES}"; GIT3=${GIT3:-/usr/bin}; GIT3=$(cd "$GIT3" && pwd) || exit 1
OUT=${OUT:-$PWD/raw}; TARGET=${TARGET:-github}; MAXNET=${MAXNET:-60}
SCRATCH=${SCRATCH:-${TMPDIR:-/tmp}}
mkdir -p "$OUT" || exit 1; OUT=$(cd "$OUT" && pwd)

T=$(mktemp -d "$SCRATCH/ci.XXXXXX") || exit 1
cd "$T" || exit 1
trap 'cd /; case $T in */ci.??????) rm -rf -- "$T";; esac' EXIT
mkdir bin3 binold homes

# git wrapper: counts network commands to github.com and enforces MAXNET, then runs the real git
wrapper() { # file, real git
  cat > "$1" <<W
#!/bin/bash
for a in "\$@"; do case \$a in fetch|clone|ls-remote|pull)
  if [ "$TARGET" = github ]; then
    c=\$(cat "$OUT/NETCOUNT" 2>/dev/null || echo 0)
    [ "\$c" -lt "$MAXNET" ] || { echo "replay.sh: MAXNET=$MAXNET reached" >&2; exit 99; }
    echo \$((c+1)) > "$OUT/NETCOUNT"
  fi; break;; esac; done
exec nice -n 19 "$2" "\$@"
W
  chmod +x "$1"; }
wrapper bin3/git "$GIT3/git"
OLDGIT=$(command -v git); wrapper binold/git "$OLDGIT"
mkdir shim; printf '#!/bin/sh\nGIT_DEFAULT_HASH=sha1 exec "%s" "$@"\n' "$T/bin3/git" > shim/git; chmod +x shim/git

if [ "$TARGET" = local ]; then
  ( export HOME=$T/homes GIT_CONFIG_NOSYSTEM=1
    g="$GIT3/git -c user.name=x -c user.email=x@example.invalid"
    $g init -q --object-format=sha1 --ref-format=files -b master origin && cd origin && echo hi > README &&
    $g add README && $g commit -q -m one && $g tag v1 ) || exit 1
  URL=file://$T/origin; SHA=$("$GIT3/git" -C origin rev-parse HEAD)
else
  URL=https://github.com/octocat/Hello-World
  SHA=${SHA:-7fd1a60b01f91b314f59955a4e4d4e80d8edf11d}   # its master, unchanged for years
fi

# ---- running one git command as the tool would -------------------------------------------------
# TENV: variables the tool adds. CLEAR=1: the tool drops the caller's environment, keeping PATH.
DIR=. ; TENV=(); CLEAR=0; WA=(); FIX=()
g() {
  local base=("PATH=$P:/usr/bin:/bin")
  [ $CLEAR = 1 ] || base+=("HOME=$H" GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 LC_ALL=C "${WA[@]}")
  echo "+ git $*"
  ( cd "$DIR" && env -i "${base[@]}" "${TENV[@]}" git "$@" ) 2>&1
}
fetched() { DIR=$1; CLEAR=0; TENV=(); echo "-- check"; g "${@:2}" rev-parse --show-object-format; g "${@:2}" cat-file -t "$SHA"; }

# ---- tools -------------------------------------------------------------------------------------
# actions/checkout f548e57: src/git-command-manager.ts:368 (init), :285 (fetch); fetch-depth 1
t_checkout() {
  TENV=(GIT_TERMINAL_PROMPT=0 GIT_LFS_SKIP_SMUDGE=1)
  g init "$T/w" && DIR=w && g remote add origin "$URL" && g config --local gc.auto 0 &&
  g -c protocol.version=2 fetch --no-tags --prune --no-recurse-submodules --depth=1 origin "+$SHA:refs/remotes/origin/master" &&
  g checkout --progress --force -B master refs/remotes/origin/master && fetched w; }
# the same with fetch-depth: 0 (src/ref-helper.ts:69)
t_checkout-full() {
  TENV=(GIT_TERMINAL_PROMPT=0 GIT_LFS_SKIP_SMUDGE=1)
  g init "$T/w" && DIR=w && g remote add origin "$URL" && g config --local gc.auto 0 &&
  g -c protocol.version=2 fetch --prune --no-recurse-submodules --no-tags origin '+refs/heads/*:refs/remotes/origin/*' '+refs/tags/*:refs/tags/*' &&
  g checkout --progress --force -B master refs/remotes/origin/master && fetched w; }
# gitlab-runner 27dbb258: shells/abstract.go:1193 (init), :1231 (fetch); refspecs come from the server
t_gitlab-runner() {
  g config -f "$T/tpl/config" init.defaultBranch none
  g init "$T/w" --template "$T/tpl" && DIR=w && g remote add origin "$URL" &&
  g -c http.userAgent=gitlab-runner fetch origin --no-recurse-submodules "+$SHA:refs/pipelines/1" +refs/heads/master:refs/remotes/origin/master --depth 20 --prune --quiet &&
  g -c submodule.recurse=false checkout -f -q "$SHA" && fetched w; }
# the same runner with FF_USE_GIT_NATIVE_CLONE (off by default): abstract.go:1291
t_gitlab-runner-native-clone() {
  g -c http.userAgent=gitlab-runner clone --no-checkout "$URL" "$T/w" --template "$T/tpl" --depth 20 --revision "$SHA" &&
  DIR=w && g config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' &&
  g -c http.userAgent=gitlab-runner fetch origin --no-recurse-submodules "+$SHA:refs/pipelines/1" --depth 20 --prune --quiet && fetched w; }
# jenkinsci/git-client-plugin a565f62: CliGitAPIImpl.java:1116 (init), :623 (fetch)
t_jenkins() {
  TENV=(GIT_TERMINAL_PROMPT=false)
  g init "$T/w" && DIR=w && g fetch --tags --force --progress -- "$URL" '+refs/heads/*:refs/remotes/origin/*' &&
  g config remote.origin.url "$URL" && g config --add remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' &&
  g checkout -f "$SHA" && fetched w; }
# moby/buildkit cf3aba9: source/git/source.go:252 (init), :1149 (fetch); util/gitutil/git_cli.go:231 (environment)
t_buildkit() {
  CLEAR=1; TENV=(GIT_TERMINAL_PROMPT=0 "GIT_SSH_COMMAND=ssh -F /dev/null" LC_ALL=C GIT_CONFIG_NOSYSTEM=1 HOME=/dev/null GIT_CONFIG_GLOBAL=/dev/null)
  local a=(-c protocol.file.allow=user --git-dir "$T/w.git" -c maintenance.autoDetach=false -c gc.autoDetach=false)
  mkdir w.git
  g "${a[@]}" -c init.defaultBranch=master init --bare "${FIX[@]}" && g "${a[@]}" remote add origin "$URL" &&
  g "${a[@]}" fetch --depth=1 --no-tags origin --force -- master:tags/master &&
  g "${a[@]}" rev-parse master && fetched . --git-dir "$T/w.git"; }
# moby/moby 4a55548: daemon/builder/remotecontext/git/gitutils.go:63,:204 (docker build without BuildKit)
t_docker-classic() {
  TENV=(GIT_PROTOCOL_FROM_USER=0 GIT_CONFIG_NOSYSTEM=1 HOME=/dev/null)
  [ "$TARGET" = local ] && TENV+=(GIT_ALLOW_PROTOCOL=file)   # the tool forbids file://, only the local copy needs it
  mkdir w; DIR=w; local a=(-c protocol.file.allow=never)
  g "${a[@]}" init && g "${a[@]}" remote add origin "$URL" &&
  g "${a[@]}" fetch --depth 1 origin -- master && g "${a[@]}" checkout FETCH_HEAD && fetched w; }
# bazelbuild/bazel 9.3.3 (b592da4fc035ac04d163aa8700b594793edadba5): tools/build_defs/repo/git_worker.bzl:153 (init), :162 (fetch)
t_bazel-9.3.3() {
  local a=(-c core.fsmonitor=false)
  g init "$T/w" && DIR=w && g "${a[@]}" remote add origin "$URL" &&
  { g "${a[@]}" fetch --depth=1 origin "$SHA" || g "${a[@]}" fetch origin "$SHA" ||
    g "${a[@]}" fetch origin 'refs/heads/*:refs/remotes/origin/*' 'refs/tags/*:refs/tags/*'; } &&
  g "${a[@]}" reset --hard "$SHA" && fetched w; }
# bazelbuild/bazel 9.4.0 (ae695b6c4615882b8eb53c87ee9f324028f11776): git_worker.bzl:153-158, format taken from the length of the commit id
t_bazel-9.4.0() {
  local a=(-c core.fsmonitor=false)
  g init --object-format=sha1 "$T/w" && DIR=w && g "${a[@]}" remote add origin "$URL" &&
  g "${a[@]}" fetch --depth=1 origin -- "$SHA" && g "${a[@]}" reset --hard "$SHA" && fetched w; }
# CMake 4.5.2: Modules/ExternalProject/gitclone.cmake.in (FetchContent uses the same)
t_cmake-4.5.2() {
  g clone --no-checkout --depth 1 --no-single-branch --config advice.detachedHead=false "$URL" w &&
  DIR=w && g checkout "$SHA" -- && fetched w; }
# CMake master 044f7a4: gitclone.cmake.in:58, GIT_SHALLOW with a full commit hash
t_cmake-master() {
  TENV=(GIT_DEFAULT_HASH=sha1); g init w && TENV=() && DIR=w &&
  g config --file .git/config --add remote.origin.url "$URL" &&
  g config --file .git/config --add remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' &&
  g fetch --depth 1 origin "+$SHA:refs/cmake/commit" && g update-ref -d refs/cmake/commit && g checkout "$SHA" -- && fetched w; }
# NixOS/nixpkgs 34fa3d5f9f53a4d2293b8ab756dfb4800c3ddccb: pkgs/build-support/fetchgit/nix-prefetch-git:125 (init), :217 (fetch), :540 (HOME)
t_nix-prefetch-git() {
  mkdir w nixhome; DIR=w; TENV=("HOME=$T/nixhome" GIT_CONFIG_NOSYSTEM=1)
  g init --initial-branch=master && g remote add origin "$URL" &&
  { g fetch --no-tags --depth=1 origin "$SHA" || g fetch --tags origin; } &&
  g checkout -b fetchgit "$SHA" && fetched w; }
# buildkite/agent 1198787: internal/job/git.go:150, checkout_workdir.go:135
t_buildkite() { mkdir w; DIR=w; g clone -v -- "$URL" . && g checkout -f "$SHA" && fetched w; }
# microsoft/azure-pipelines-agent baf13af: src/Agent.Plugins/GitCliManager.cs:194 (init), :246 (fetch)
t_azure-pipelines() {
  TENV=(GIT_TERMINAL_PROMPT=0)
  g init "$T/w" && DIR=w && g remote add origin "$URL" && g config gc.auto 0 &&
  g fetch --force --tags --prune --prune-tags --progress --no-recurse-submodules origin --depth=1 "+$SHA:refs/remotes/origin/$SHA" &&
  g checkout --progress --force "refs/remotes/origin/$SHA" && fetched w; }
# drone/drone-git 39d233b: posix/clone-commit:9 (init), :40 (fetch)
t_drone() {
  mkdir w; DIR=w; g init && g remote add origin "$URL" && g fetch --depth=50 origin +refs/heads/master: &&
  g checkout "$SHA" -b master && fetched w; }
# woodpecker-ci/plugin-git ff9c861: plugin.go:474 (init), :577 (fetch)
t_woodpecker() {
  mkdir w; DIR=w; g init --object-format sha1 -b master && g remote add origin "$URL" &&
  g fetch --no-tags --depth=1 --filter=tree:0 origin "+$SHA:" && g reset --hard -q "$SHA" && fetched w; }
# tektoncd-catalog/git-clone e1b1faf: image/git-init/git/git.go:137 (init), :202 (fetch)
t_tekton() {
  g init "$T/w" && DIR=w && g config --add --global safe.directory "$T/w" && g remote add origin "$URL" &&
  g config http.sslVerify true && { g config --unset remote.origin.fetch; true; } &&
  g fetch --recurse-submodules=yes --depth=1 origin --update-head-ok --force -- master &&
  g show -q --pretty=format:%H FETCH_HEAD -- && g checkout -f FETCH_HEAD && fetched w; }
# argoproj/argo-cd 8e80621: util/git/client.go:1380 (init), :1394 (fetch) (only the optimized ls-remote; the tool falls back on error)
t_argocd-head() {
  mkdir w; DIR=w; TENV=(HOME=/dev/null GIT_LFS_SKIP_SMUDGE=1 GIT_TERMINAL_PROMPT=false)
  g init --bare --quiet . &&
  g --git-dir=. -c protocol.version=2 fetch --dry-run --porcelain --no-tags --depth=1 --filter=tree:0 -- "$URL" HEAD && fetched w --git-dir=.; }
# hashicorp/go-getter 6745277: get_git.go:269 (init), only when the target directory exists
t_go-getter-update() {
  mkdir w; DIR=w; g init && g remote add origin -- "$URL" && g fetch --tags && g fetch origin -- master &&
  g reset --hard FETCH_HEAD && g checkout "$SHA" && fetched w; }
# hashicorp/terraform ff79b3b removes the directory first (internal/initwd/module_install.go:240), so go-getter clones
t_terraform() { g ls-remote --symref -- "$URL" HEAD && g clone -- "$URL" "$T/w" && DIR=w && g checkout "$SHA" && fetched w; }
# Homebrew/install 6e00322: install.sh:1042 (init), :1061 (fetch); tried 5 times by the tool, once here
t_homebrew-install() {
  mkdir w; DIR=w; g -c init.defaultBranch=main init --quiet && g config remote.origin.url "$URL" &&
  g config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' && g config --bool fetch.prune true &&
  g config --bool core.autocrlf false && g config --bool core.symlinks true &&
  g fetch --quiet --progress --force origin && g remote set-head origin --auto && fetched w; }
# Homebrew/brew 3879f06: Library/Homebrew/cmd/update.sh:99 (init), :109 (fetch); bin/brew:347 clears the environment
t_homebrew-update() {
  CLEAR=1; TENV=("HOME=$H"); mkdir w; DIR=w; local a=(-c core.hooksPath=/dev/null)
  g "${a[@]}" init && g "${a[@]}" config remote.origin.url "$URL" &&
  g "${a[@]}" config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' && g "${a[@]}" config fetch.prune true &&
  g "${a[@]}" fetch --force --tags origin && g "${a[@]}" reset --hard "$SHA" && fetched w; }
# mesonbuild/meson bc776db: mesonbuild/wrap/wrap.py:747 (init), :750 (fetch); wrap-git with depth and a full commit
t_meson() {
  g -c init.defaultBranch=meson-dummy-branch init w && DIR=w && g remote add origin "$URL" &&
  g fetch --depth 1 origin "$SHA" && g -c advice.detachedHead=false checkout "$SHA" -- && fetched w; }
# swiftlang/swift-package-manager 899df27: Sources/SourceControl/GitRepository.swift:292
t_swiftpm() { g clone -c core.symlinks=true -c core.fsmonitor=false -c core.longpaths=true --mirror "$URL" "$T/w.git" && fetched . --git-dir "$T/w.git"; }
# CocoaPods/cocoapods-downloader e685164: lib/cocoapods-downloader/git.rb:136, clone_arguments
t_cocoapods() { g clone "$URL" "$T/w" --template= --single-branch --depth 1 && fetched w; }
# dagger/dagger 3cd445a: core/git_remote.go:1240 (init), :977 (fetch); util/gitutil/cli.go:340 (environment)
t_dagger() {
  CLEAR=1; TENV=(GIT_TERMINAL_PROMPT=0 "GIT_SSH_COMMAND=ssh -F /dev/null" GIT_ASKPASS=echo GIT_CONFIG_NOSYSTEM=1 HOME=/dev/null LC_ALL=C)
  local a=(-c protocol.file.allow=user --git-dir "$T/w.git"); mkdir w.git
  g "${a[@]}" -c init.defaultBranch=main init --bare --quiet "${FIX[@]}" && g "${a[@]}" remote add origin "$URL" &&
  g "${a[@]}" fetch --progress --no-tags --update-head-ok --force --depth=1 origin "$SHA:refs/dagger.fetched/$SHA" && fetched . --git-dir "$T/w.git"; }
# renovatebot/renovate fdf82b3: lib/util/git/index.ts:583 (simple-git)
t_renovate() { mkdir w; DIR=w; g clone -b master --filter=blob:none "$URL" . && fetched w; }
# dependabot/dependabot-core b6ba589: common/lib/dependabot/git_metadata_fetcher.rb:389
t_dependabot() { g clone --bare --filter=tree:0 "$URL" "$T/w.git" && fetched . --git-dir "$T/w.git"; }
# kubernetes-sigs/kustomize 5fcaa5b: api/internal/git/cloner.go:22 (init), :35 (fetch)
t_kustomize() { mkdir w; DIR=w; g init && g remote add origin "$URL" && g fetch --depth=1 "$URL" HEAD && g checkout FETCH_HEAD && fetched w; }
# kubernetes-sigs/prow 6bd4a07: pkg/pod-utils/clone/clone.go:231 (init), :263 (fetch); retried 9 times by the tool
t_prow() { mkdir w; DIR=w; g init && g fetch "$URL" --tags --prune && g fetch "$URL" "$SHA" && g checkout "$SHA" && fetched w; }
# podman-container-tools/buildah abaf02a: pkg/tmpdir/url.go:142 (init), :160 (fetch) (podman build <git url>)
t_buildah() {
  g init "$T/w" && DIR=w && g remote add origin "$URL" && g fetch -u --depth=1 origin -- master &&
  g checkout FETCH_HEAD && fetched w; }
# microsoft/vcpkg 4a8137c: scripts/cmake/vcpkg_from_git.cmake:82 (init), :88 (fetch)
t_vcpkg() { g init "$T/w" && DIR=w && g fetch "$URL" "$SHA" --depth 1 -n && g rev-parse "$SHA" && fetched w; }
# microsoft/vcpkg-tool 934248d: src/vcpkg/vcpkgpaths.cpp:960 (init), :968 (fetch), git registries
t_vcpkg-registry() {
  local a=("--git-dir=$T/w/.git" "--work-tree=$T/w"); mkdir w
  g "${a[@]}" init && g "${a[@]}" fetch --no-tags --update-shallow -- "$URL" +HEAD:refs/vcpkg/x &&
  g "${a[@]}" rev-parse refs/vcpkg/x && fetched w; }
# conan-io/conan 9be915e: conan/tools/scm/git.py:248 (init), :250 (fetch), Git.fetch_commit
t_conan() { mkdir w; DIR=w; g init && g remote add origin "$URL" && g fetch --depth 1 origin "$SHA" && g checkout FETCH_HEAD && fetched w; }
# zephyrproject-rtos/west 2200080: src/west/app/project.py:1997 (init), :2177 (fetch)
t_west() {
  g init --initial-branch=init_placeholder "$T/w" && DIR=w && g remote add -- origin "$URL" &&
  g fetch -f --tags -- "$URL" 'refs/heads/*:refs/west/*' && g checkout --detach "$SHA" && fetched w; }

ALL="checkout checkout-full gitlab-runner gitlab-runner-native-clone jenkins buildkit docker-classic bazel-9.3.3 bazel-9.4.0
cmake-4.5.2 cmake-master nix-prefetch-git buildkite azure-pipelines drone woodpecker tekton argocd-head go-getter-update terraform
homebrew-install homebrew-update meson swiftpm cocoapods dagger renovate dependabot kustomize prow buildah vcpkg vcpkg-registry conan west"

row() { # tool, arm
  local tool=$1 arm=$2 f rc; f=$OUT/$tool.$arm.$TARGET.txt
  declare -F "t_$tool" >/dev/null || { echo "unknown tool $tool, see: replay.sh list" >&2; return 2; }
  R=$(mktemp -d "$T/run.XXXXXX") || exit 1
  ( T=$R; cd "$T" || exit 1; mkdir home tpl; H=$T/home; P=$BASE/bin3
    case $arm in
      plain) ;;
      env) WA=(GIT_DEFAULT_HASH=sha1);;
      config) env -i PATH="$P:/usr/bin:/bin" HOME="$H" GIT_CONFIG_NOSYSTEM=1 git config --global init.defaultObjectFormat sha1
              grep -q 'defaultObjectFormat = sha1' "$H/.gitconfig" || { echo "replay.sh: could not write the global config"; exit 2; };;
      fix) FIX=(--object-format=sha1);;
      shim) P=$BASE/shim;;
      today) P=$BASE/binold;;
      *) echo "unknown arm $arm" >&2; exit 2;;
    esac
    echo "# $tool, arm $arm, target $TARGET, $(env -i PATH="$P:/usr/bin:/bin" git version), $(date -u +%FT%TZ)"
    "t_$tool"; echo "rc=$?"
  ) 2>&1 | sed "s|$R|\$T|g; s|$BASE|\$BASE|g" > "$f"
  rc=$(sed -n 's/^rc=//p' "$f" | tail -1)
  if [ "$rc" = 0 ] && grep -qx commit "$f"; then res=WORKS; else res=FAILS; fi
  if grep -q 'MAXNET=.* reached' "$f"; then res=NOT-RUN; fi
  printf '%-27s %-7s %-7s %-8s %s\n' "$tool" "$arm" "$TARGET" "$res" "$(grep -m1 -E '^(fatal|error):' "$f")"
}
BASE=$T
case ${1:-} in
  list) printf '%s\n' $ALL;;
  '') sed -n '3,28s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit 2;;
  all) [ "$TARGET" = local ] || { echo 'all is for TARGET=local; name single rows for github.com' >&2; exit 2; }
       for t in $ALL; do case $t in buildkit|dagger) A="today plain env config fix shim";; *) A="today plain env config";; esac
         for a in $A; do row "$t" "$a"; done; done;;
  *) t=$1; shift; [ $# -gt 0 ] || set -- plain env config; for a; do row "$t" "$a"; done;;
esac
