#!/bin/bash
# Existing tool: none found (searched GitHub for Paketo builds with npm 12, 2026-12-24)
# Paketo with npm 12: first only official images, then npm-install 2.4.2 built from source, as it is and repaired: ./paketo-repair.sh   Needs Docker and Go.
. "$(dirname "$0")/node.sh" 27.0.0-alpha.0.5.0
unset NODE_OPTIONS
curl -fsSL -o "$work/pack.tgz" https://github.com/buildpacks/pack/releases/download/v0.41.0/pack-v0.41.0-linux.tgz
echo "bfe7d0d2db7516eb1dd3d17a001746cd11e5ac2263f097ca43987fe32f69ed30  $work/pack.tgz" | sha256sum -c --quiet
tar -xzf "$work/pack.tgz" -C "$work" pack
app() {   # name, dependency, version, server.js, allowScripts
  mkdir "$work/$1"; cd "$work/$1"
  echo "{\"name\":\"made-up\",\"version\":\"1.0.0\",\"main\":\"server.js\",\"dependencies\":{\"$2\":\"$3\"}${5:+,\"allowScripts\":{\"$5\":true\}}}" > package.json
  echo "$4" > server.js; node -e 'JSON.parse(require("fs").readFileSync("package.json"))'
}
plain='console.log("two days are", require("ms")("2 days"))'
native='const d = require("unix-dgram"); console.log("native module loaded:", typeof d.createSocket)'
app ci ms 2.1.3 "$plain"; npm install --silent; rm -r node_modules
app install ms 2.1.3 "$plain"
app rebuild ms 2.1.3 "$plain"; npm install --silent
app native unix-dgram 2.0.7 "$native" unix-dgram; npm install --silent --ignore-scripts
app native-not-allowed unix-dgram 2.0.7 "$native"; npm install --silent --ignore-scripts
build() {   # name of the case, app, then options of pack build
  local name=$1 app=$2 rc=0 ran=; shift 2
  "$work/pack" build "made-up-image" --path "$work/$app" --trust-builder --no-color --clear-cache "$@" > "$work/log" 2>&1 || rc=$?
  block "pack build, $name" "$work/log" 90
  [ $rc != 0 ] || ran=$(docker run --rm made-up-image 2>&1 | grep -E 'two days|native module|rror' | head -1 || true)
  say "paketo-repair $name" "pack exit $rc | image says: ${ran:-nothing} | $(grep -m2 -oE "Running 'npm (ci|install|rebuild)[^']*'" "$work/log" | tr '\n' ' ' || true) | $(grep -E 'npm (error|ERR!)' "$work/log" | head -3 | sed 's/.*npm /npm /' | tr '\n' ';') | headers fetched: $(grep -cE 'node-v[0-9][^ ]*headers' "$work/log" || true)"
  docker rmi -f made-up-image >/dev/null 2>&1 || true
}
official=(--builder paketobuildpacks/ubuntu-noble-builder@sha256:512d54d31a73972c2d3109d9e491a5ef5194d2e990b9e8f0cba18ebd6e05d0f6)

cp -r "$here/node-tar" "$work/buildpack"; cp -r "$work/node" "$work/buildpack/node"
source() {   # name; the source of 2.4.2, checked by its commit
  git clone -q --depth 1 --branch v2.4.2 https://github.com/paketo-buildpacks/npm-install "$work/src-$1"; cd "$work/src-$1"
  [ "$(git rev-parse HEAD)" = 5644815810263d538755eb8f580481edde15ffc5 ]
}
make_buildpack() {
  cd "$work/src-$1"; git diff | cat; mkdir -p "$work/bp-$1/bin"
  CGO_ENABLED=0 go build -o "$work/bp-$1/bin/run" ./run; CGO_ENABLED=0 go build -o "$work/bp-$1/bin/setup-symlinks" ./cmd/setup-symlinks
  ln -s run "$work/bp-$1/bin/build"; ln -s run "$work/bp-$1/bin/detect"
  sed '0,/^\[buildpack\]$/s//[buildpack]\n  version = "2.4.2"/' buildpack.toml > "$work/bp-$1/buildpack.toml"
}
source as-it-is; make_buildpack as-it-is
source dropped; sed -i 's/"--unsafe-perm", //' ci_build_process.go install_build_process.go
sed -i 's/args = \[\]string{"rebuild", fmt.Sprintf("--nodedir=%s", nodeHome)}/args = []string{"rebuild"}/; /nodeHome, _ := /d' rebuild_build_process.go; make_buildpack dropped
source variable; sed -i 's/"--unsafe-perm", //' ci_build_process.go install_build_process.go
sed -i 's/args = \[\]string{"rebuild", fmt.Sprintf("--nodedir=%s", nodeHome)}/args = []string{"rebuild"}\n\tenv = append(env, fmt.Sprintf("npm_config_nodedir=%s", nodeHome))/' rebuild_build_process.go; make_buildpack variable
ours() {   # name of the case, app, buildpack, builder
  build "$1" "$2" --builder "${4:-paketobuildpacks/ubuntu-noble-builder@sha256:512d54d31a73972c2d3109d9e491a5ef5194d2e990b9e8f0cba18ebd6e05d0f6}" --buildpack "$work/buildpack" --buildpack "$work/bp-$3" \
    --buildpack docker.io/paketobuildpacks/node-start:2.8.2@sha256:592acb24a32df6600e1261bb4f665d1b4863fcc3a068683f8fcd37a1cd752ff7 --env NPM_CONFIG_LOGLEVEL=http
}
full=paketobuildpacks/builder-jammy-full@sha256:516174e76d0deffad5a92adcbdda39bf834a9f6ca6b08635254a69cef5603e9d   # has Python and a compiler
on26() {   # name of the case, buildpack, npm: Paketo's own Node 26
  build "$1" native --builder "$full" --buildpack docker.io/paketobuildpacks/node-engine:9.1.1@sha256:fa6e2a0babbf7bec21ae412d0c7facf0dd24234f23fdf315cbd2276bdd601ca2 --buildpack "$work/bp-$2" \
    --buildpack docker.io/paketobuildpacks/node-start:2.8.2@sha256:592acb24a32df6600e1261bb4f665d1b4863fcc3a068683f8fcd37a1cd752ff7 --env BP_NODE_VERSION=26.15.0 --env "BP_NPM_VERSION=$3" --env NPM_CONFIG_LOGLEVEL=http
}
on26 "Node 26, npm 11.21.3, as it is, native module" as-it-is 11.21.3
on26 "Node 26, npm 12.2.3, both flags dropped, native module" dropped 12.2.3
on26 "Node 26, npm 12.2.3, nodedir as a variable, native module" variable 12.2.3
