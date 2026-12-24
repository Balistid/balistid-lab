# Existing tool: none found (searched GitHub for whole tools run on the Node 27 alpha, 2026-12-24)
# . node.sh VERSION: Node from nodejs.org with the npm it ships, first in PATH
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd); work=$(mktemp -d)
case $1 in
  26.15.1) sum=382e7f8a496c242fcfa2063d23d7904cb5b0629a6cb059e26548f047511e41ae;;
  27.0.0-alpha.0.5.0) sum=96b52475cacb077d556c1a9669d7b5a5bd7ca61589520df18716d47a8db9c812;;
esac
curl -fsSL -o "$work/node.tar.xz" "https://nodejs.org/dist/v$1/node-v$1-linux-x64.tar.xz"
echo "$sum  $work/node.tar.xz" | sha256sum -c --quiet
mkdir "$work/node"; tar -xJf "$work/node.tar.xz" -C "$work/node" --strip-components=1
export PATH="$work/node/bin:$PATH" npm_config_update_notifier=false npm_config_audit=false npm_config_fund=false DO_NOT_TRACK=1
arm="node $(node -p process.version | tr -d v), npm $(npm --version)"
say() { echo "RESULT $1 | $arm | $2"; }
block() { echo "::group::$1"; tail -n "${3:-60}" "$2"; echo "::endgroup::"; }
