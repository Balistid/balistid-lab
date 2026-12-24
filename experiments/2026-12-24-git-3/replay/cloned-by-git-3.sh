#!/bin/bash
# Existing tool: none found (searched GitHub and the web for tools opening a repository cloned by Git 3.0, 2026-12-24)
# An ordinary SHA-1 repository, cloned once by today's git and once by a git with the 3.0 defaults: who can open the clone?
#   GIT3=dir GIT2_34=dir GIT2_43=dir JJ=file GIX=file GITUI=file LFS=dir ./cloned-by-git-3.sh     no network
set -u
T=$(mktemp -d "${TMPDIR:-/tmp}/clone3.XXXXXX") || exit 1; cd "$T" || exit 1; mkdir h
export HOME=$T/h GIT_CONFIG_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 LC_ALL=C.UTF-8 TERM=xterm
git config --global user.email made-up@example.invalid; git config --global user.name made-up; git config --global init.defaultBranch main
git init -q --object-format=sha1 --ref-format=files src
(cd src && for i in 1 2 3; do echo $i > f$i; git add -A; git commit -qm "commit $i"; done; git tag v1)
git clone -q "file://$T/src" today; "$GIT3/git" clone -q "file://$T/src" by3
look() {   # tool, command: prints its exit code and the last line, or the line that names the format
  local name=$1 out rc said; shift
  out=$(cd "$T/$r" && timeout 15 "$@" 2>&1 < /dev/null | sed 's/\x1b[[(][0-9;?]*[A-Za-z]//g' | tr -d '\r\000'; exit "${PIPESTATUS[0]}"); rc=$?
  said=$(grep -m1 -oiE 'unknown repository extension[^│]*|unsupported[^│]*(refstorage|reftable)[^│]*|commit 3' <<< "$out" || tail -1 <<< "$out")
  if grep -qi 'refstorage\|reftable' <<< "$out"; then rc=fails; elif [ "$name" != gitui ] && [ $rc != 0 ]; then rc=fails; else rc=works; fi
  printf '%s\t%s\t%s\t%s\n' "$r" "$name" "$rc" "$(sed "s|$T|\$T|g" <<< "${said:0:140}")"
}
echo "# $(git --version); $("$GIT3/git" --version) with the 3.0 defaults"
for r in today by3; do
  echo "# $r: $(git -C "$T/$r" rev-parse --show-object-format --show-ref-format | tr '\n' ' ')"
  look "git 2.34.1" "$GIT2_34/git" log --oneline -1
  look "git 2.43.0" "$GIT2_43/git" log --oneline -1
  look "jj" "$JJ" git init --colocate; rm -rf -- "$T/$r/.jj"
  look "gitoxide" "$GIX" log
  look "gitui" script -qec "stty rows 40 cols 160; timeout -s INT 4 '$GITUI'" /dev/null
  look "Git LFS" env "PATH=$LFS:$PATH" git-lfs ls-files --all
  look "starship" starship module git_branch
done
cd / && rm -rf -- "$T"
