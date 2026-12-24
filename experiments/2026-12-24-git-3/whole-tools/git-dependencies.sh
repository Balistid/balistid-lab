#!/bin/bash
# Existing tool: none found (searched GitHub and the web for a test of npm and pnpm git dependencies with another default hash, 2026-12-24)
# npm and pnpm install npm/ini from GitHub, as a public repository and as a private one. Private means here: github.com and
# codeload.github.com answer 404 to the tool, and only git reaches the repository.
# It changes /etc/hosts, the trusted certificates and git's system config, so run it only on a machine that is thrown away.
set -eu
[ "${GITHUB_ACTIONS:-}" = true ] || { echo "only for a machine that is thrown away; set GITHUB_ACTIONS=true if this is one" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd); work=$(mktemp -d); real=$(command -v git)
tip=1d4a671a1a33c516a5677078c64a1ce602bba24c old=d2c4dc321084d06ff31bcea34e2a44d64ec99ced
npm install --silent --no-fund --no-audit --prefix "$work/npm" npm@12.2.3
npm install --silent --no-fund --no-audit --prefix "$work/pnpm12" pnpm@12.30.1
npm install --silent --no-fund --no-audit --prefix "$work/pnpm11" pnpm@11.29.1
mkdir "$work/new-git"; sed "s|^real=.*|real=$real|; s|@DEFAULT@|sha256|; s|@FORCE@||" "$here/git-new-default.sh" > "$work/new-git/git"; chmod +x "$work/new-git/git"
echo "VERSIONS git-dependencies | $(git --version) | node $(node --version) | npm $("$work/npm/node_modules/.bin/npm" --version) | pnpm $("$work/pnpm12/node_modules/.bin/pnpm" --version) and $("$work/pnpm11/node_modules/.bin/pnpm" --version)"

one() {   # public or private, tool, what, spec, arm, then variables
  local where=$1 tool=$2 what=$3 spec=$4 arm=$5 d rc=0 installed=no path=$PATH cmd; shift 5
  d=$(mktemp -d "$work/run.XXXXXX"); mkdir "$d/h" "$d/app"
  printf '{"name":"made-up","version":"1.0.0","private":true,"dependencies":{"ini":"%s"}}\n' "$spec" > "$d/app/package.json"
  [ "$arm" != new-default-variable-sha1 ] || path=$work/new-git:$PATH
  case $tool in npm) cmd="install --allow-git=all --no-audit --no-fund --ignore-scripts";; *) cmd="install --ignore-scripts --no-frozen-lockfile";; esac
  (cd "$d/app" && env "HOME=$d/h" "PATH=$path" CI=1 "GIT_TRACE=$d/trace" "NODE_EXTRA_CA_CERTS=$work/cert.pem" "$@" timeout 240 "$work/$tool/node_modules/.bin/${tool%1[12]}" $cmd) > "$d/log" 2>&1 || rc=$?
  [ ! -f "$d/app/node_modules/ini/package.json" ] || installed=yes
  echo "RESULT $tool | $where, $what | $arm | exit $rc | installed: $installed | $(grep -m1 -ohE "fatal: .*" "$d/log" "$d"/h/.npm/_logs/* 2>/dev/null | head -1 | cut -c1-140 || true)"
  echo "GIT $tool | $where, $what | $arm | $(grep -ohE "(built-in|exec): git (init|clone|fetch|ls-remote).*" "$d/trace" 2>/dev/null | sed -E 's/^[a-z-]+: //; s|/tmp/[^ ]*|<tmp>|g; s|/home/[^ ]*|<tmp>|g' | cut -c1-120 | uniq | head -6 | tr '\n' ';')"
  echo "::group::log"; tail -40 "$d/log"; echo "::endgroup::"
}
arms() { one "$@" unchanged; one "$@" variable-sha256 GIT_DEFAULT_HASH=sha256; one "$@" new-default-variable-sha1 GIT_DEFAULT_HASH=sha1; }
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=github.com -addext "subjectAltName=DNS:github.com,DNS:codeload.github.com" -keyout "$work/key.pem" -out "$work/cert.pem" 2>/dev/null
for tool in pnpm12 pnpm11; do arms public $tool "a commit" "github:npm/ini#$tip"; done
arms public npm "a pull request" "git+https://github.com/npm/ini.git#refs/pull/332/head"

sudo "$real" config --system http.curloptResolve "github.com:443:$(getent ahostsv4 github.com | awk 'NR==1{print $1}')"
sudo cp "$work/cert.pem" /usr/local/share/ca-certificates/made-up.crt; sudo update-ca-certificates >/dev/null 2>&1
printf 'require("https").createServer({key:fs.readFileSync(process.argv[1]),cert:fs.readFileSync(process.argv[2])},(q,s)=>{console.log(q.method,q.headers.host,q.url);s.writeHead(404);s.end("Not Found")}).listen(443,"127.0.0.1")' > "$work/404.js"
sudo "$(command -v node)" -e "$(cat "$work/404.js")" "$work/key.pem" "$work/cert.pem" > "$work/404.log" 2>&1 &
printf '127.0.0.1 github.com\n127.0.0.1 codeload.github.com\n' | sudo tee -a /etc/hosts >/dev/null; sleep 2
echo "CHECK the tool sees $(curl -s -o /dev/null -w '%{http_code}' https://github.com/npm/ini) and $(curl -s -o /dev/null -w '%{http_code}' https://codeload.github.com/npm/ini/tar.gz/$tip), git sees $(git ls-remote https://github.com/npm/ini.git HEAD | cut -c1-12)"
for tool in pnpm12 pnpm11; do arms private $tool "a commit" "github:npm/ini#$tip"; done
arms private npm "a pull request" "git+https://github.com/npm/ini.git#refs/pull/332/head"
arms private npm "a branch" "git+https://github.com/npm/ini.git#main"
arms private npm "an older commit, no branch or tag" "git+https://github.com/npm/ini.git#$old"
echo "::group::what was answered with 404"; sort "$work/404.log" | uniq -c; echo "::endgroup::"
