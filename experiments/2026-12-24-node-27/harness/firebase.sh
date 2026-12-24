#!/bin/bash
# Existing tool: none found (searched GitHub for firebase-tools on the Node 27 alpha, 2026-12-24)
# firebase-tools 16.0.1 with its emulators, no account: ./firebase.sh VERSION [NPM]
. "$(dirname "$0")/node.sh"
export HOME="$work/home" CI=true FIREBASE_CLI_EXPERIMENTS=webframeworks
mkdir -p "$HOME/.config/configstore" "$work/tools"; echo '{"usage":false}' > "$HOME/.config/configstore/firebase-tools.json"
cd "$work/tools"; npm init -y >/dev/null; npm install firebase-tools@16.0.1 > "$work/install.log" 2>&1 || true; block "npm install firebase-tools" "$work/install.log" 30
firebase="$work/tools/node_modules/.bin/firebase"; echo "firebase-tools $("$firebase" --version)"

express() {   # name of the case
  local rc=0; rm -rf "$work/express"; mkdir -p "$work/express/public"; cd "$work/express"
  echo '{"name":"made-up-app","version":"1.0.0","main":"index.js","directories":{"serve":"public"},"scripts":{"build":"true"},"dependencies":{"express":"4.21.2"}}' > package.json
  echo 'const app = require("express")(); app.get("/hello", (_, res) => res.send("hello from Express")); module.exports = app;' > index.js
  echo '{"hosting":{"source":".","ignore":["node_modules"],"frameworksBackend":{"region":"us-central1"}},"emulators":{"ui":{"enabled":false},"hosting":{"port":5000},"functions":{"port":5001}}}' > firebase.json
  npm install --silent
  timeout 400 "$firebase" emulators:exec --project demo-made-up --only hosting,functions 'curl -sS -m 60 http://127.0.0.1:5000/hello > page.txt' > "$work/$1.log" 2>&1 || rc=$?
  block "firebase, $1" "$work/$1.log" 80
  say "firebase $1" "exit $rc | page: $(head -c 100 page.txt 2>/dev/null | tr '\n' ' ') | $(grep -m1 -E 'is not a function|rror:' "$work/$1.log" || true)"
}
express express
mkdir -p "$work/sdk/functions"; cd "$work/sdk"
echo '{"functions":{"source":"functions"},"emulators":{"ui":{"enabled":false},"functions":{"port":5002}}}' > firebase.json
echo '{"name":"functions","main":"index.js","engines":{"node":"24"},"dependencies":{"firebase-functions":"6.0.1","firebase-admin":"12.7.0"}}' > functions/package.json
echo 'exports.hi = require("firebase-functions/v2/https").onRequest((_, res) => res.send("hi"));' > functions/index.js
(cd functions && npm install --silent); rc=0
timeout 300 "$firebase" emulators:exec --debug --project demo-made-up --only functions 'curl -sS -m 60 http://127.0.0.1:5002/demo-made-up/us-central1/hi > page.txt' > "$work/sdk.log" 2>&1 || rc=$?
grep -v DEBUG "$work/sdk.log" > "$work/sdk-seen.log" || true; sed -i 's/^\[[^]]*\] *//' "$work/sdk-seen.log"; block "firebase, old SDK" "$work/sdk.log" 60
say "firebase old SDK" "exit $rc | page: $(cat page.txt 2>/dev/null) | outdated warning: $(grep -c 'outdated version of firebase-functions' "$work/sdk.log" || true) | $(grep -m1 -oE 'checkFunctionsSDKVersion.*' "$work/sdk.log" || echo 'debug log says nothing about the check')"
case $(npm --version) in 12*)
  file=$work/tools/node_modules/firebase-tools/lib/frameworks/express/index.js; grep -n 'JSON.parse(packResults' "$file"
  sed -i 's/JSON\.parse(packResults\.toString())/[JSON.parse(packResults.toString())].flatMap((x) => Array.isArray(x) ? x : Object.values(x))/' "$file"; grep -n 'packResults' "$file"
  express express-repaired;;
esac
