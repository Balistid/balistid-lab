#!/bin/bash
# Existing tool: none found (searched GitHub for Paketo builds on the Node 27 alpha, 2026-12-24)
# Three small apps through Paketo's npm-install buildpack; Node comes from node-tar/: ./paketo.sh VERSION   Needs Docker.
. "$(dirname "$0")/node.sh"
curl -fsSL -o "$work/pack.tgz" https://github.com/buildpacks/pack/releases/download/v0.41.0/pack-v0.41.0-linux.tgz
echo "bfe7d0d2db7516eb1dd3d17a001746cd11e5ac2263f097ca43987fe32f69ed30  $work/pack.tgz" | sha256sum -c --quiet
tar -xzf "$work/pack.tgz" -C "$work" pack
cp -r "$here/node-tar" "$work/buildpack"; cp -r "$work/node" "$work/buildpack/node"
app() {
  mkdir "$work/$1"; cd "$work/$1"
  echo '{"name":"made-up","version":"1.0.0","main":"server.js","dependencies":{"ms":"2.1.3"}}' > package.json
  echo 'console.log("two days are", require("ms")("2 days"))' > server.js
  [ "$1" = install ] || npm install --silent
  [ "$1" != ci ] || rm -r node_modules
}
for case in ci install rebuild; do
  app $case; rc=0
  "$work/pack" build "made-up-$case" --path "$work/$case" --trust-builder --no-color --pull-policy if-not-present \
    --builder paketobuildpacks/ubuntu-noble-builder-buildpackless@sha256:12aabde8c6c15e58fe932e4971a526475e9f4e9a115755153d15e455d6155514 \
    --buildpack "$work/buildpack" \
    --buildpack docker.io/paketobuildpacks/npm-install:2.4.2@sha256:c5c6ec53541a3880d20ff4ee866d1ea326dd303ec0d3f51229c5e1c1aada1871 \
    --buildpack docker.io/paketobuildpacks/node-start:2.8.2@sha256:592acb24a32df6600e1261bb4f665d1b4863fcc3a068683f8fcd37a1cd752ff7 > "$work/$case.log" 2>&1 || rc=$?
  block "pack build, $case" "$work/$case.log" 70
  ran=$([ $rc != 0 ] || docker run --rm "made-up-$case" 2>&1 | tail -1 || true)
  say "paketo $case" "pack exit $rc | image says: ${ran:-nothing} | $(grep -m1 -oE "Running 'npm [^']*'" "$work/$case.log" || true) | $(grep -E 'npm (error|ERR!)' "$work/$case.log" | head -3 | sed 's/.*npm /npm /' | tr '\n' ';')"
done
