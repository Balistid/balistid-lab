#!/bin/sh
# Existing tool: none found (searched GitHub and the web for a stand-in for the Git 3.0 default hash, 2026-12-24)
# Stands in front of the real git and changes one thing: the default hash of new repositories.
# Like a real default, it gives way to GIT_DEFAULT_HASH and to init.defaultObjectFormat, also as `git -c`. FORCE wins over both.
# Needs Git 2.47 or later, older ones do not know init.defaultObjectFormat.
real=/opt/real-git/git
default=@DEFAULT@
force=@FORCE@
weakest=
if [ -n "$force" ]; then
  export GIT_DEFAULT_HASH="$force"
elif [ -n "$default" ] && [ -z "${GIT_DEFAULT_HASH:-}" ] && [ -z "$($real config --get init.defaultObjectFormat 2>/dev/null)" ]; then
  weakest="-c init.defaultObjectFormat=$default"   # in front, so that a -c of the caller wins
fi
case ${0##*/} in git-*) set -- "${0##*/git-}" "$@";; esac   # git-upload-pack and others can be links to git
exec $real ${weakest:-} "$@"
