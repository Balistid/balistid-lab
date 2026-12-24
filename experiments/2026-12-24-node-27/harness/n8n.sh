#!/bin/bash
# Existing tool: none found (searched GitHub for n8n on the Node 27 alpha, 2026-12-24)
# n8n 2.50.20 with two webhooks, one of them wants a header: ./n8n.sh VERSION
. "$(dirname "$0")/node.sh"
export N8N_USER_FOLDER="$work/data" N8N_ENCRYPTION_KEY=made-up-key N8N_DIAGNOSTICS_ENABLED=false N8N_VERSION_NOTIFICATIONS_ENABLED=false N8N_TEMPLATES_ENABLED=false N8N_PERSONALIZATION_ENABLED=false N8N_LOG_LEVEL=info
cat > "$work/credential.json" <<'J'
[{"id":"madeupcred000001","name":"made-up header","type":"httpHeaderAuth","data":{"name":"X-Made-Up","value":"right"}}]
J
hook() { echo "{\"id\":\"$1\",\"name\":\"$2\",\"active\":false,\"settings\":{},\"connections\":{},\"nodes\":[{\"id\":\"$3\",\"name\":\"Webhook\",\"type\":\"n8n-nodes-base.webhook\",\"typeVersion\":2,\"position\":[0,0],\"webhookId\":\"$3\",\"parameters\":{\"httpMethod\":\"GET\",\"path\":\"$2\",\"options\":{}$4}$5}]}"; }
echo "[$(hook madeupflow000001 open 11111111-1111-4111-8111-111111111111 "" ""),$(hook madeupflow000002 locked 22222222-2222-4222-8222-222222222222 ',"authentication":"headerAuth"' ',"credentials":{"httpHeaderAuth":{"id":"madeupcred000001","name":"made-up header"}}')]" > "$work/flows.json"
python3 -I -m json.tool "$work/flows.json" >/dev/null
setup() {   # name of the case, then the npm that installs
  local name=$1 rc=0; shift; rm -rf "$work/app"; mkdir "$work/app"; cd "$work/app"; echo '{"name":"made-up","private":true}' > package.json
  { "$@" install --ignore-scripts n8n@2.50.20 && npm --prefix node_modules/sqlite3 run install; } > "$work/$name-install.log" 2>&1 || rc=$?
  block "install, $name" "$work/$name-install.log" 40
  say "n8n install, $name" "exit $rc | $("$@" --version) | $(node_modules/.bin/n8n --version 2>&1 | tail -1 | cut -c1-200)"
}
try() {
  local name=$1 up=no; rm -rf "$work/data"; mkdir "$work/data"; cd "$work/app"
  { node_modules/.bin/n8n import:credentials --input="$work/credential.json" && node_modules/.bin/n8n import:workflow --input="$work/flows.json" &&
    node_modules/.bin/n8n publish:workflow --id=madeupflow000001 && node_modules/.bin/n8n publish:workflow --id=madeupflow000002; } > "$work/$name.log" 2>&1 || true
  node_modules/.bin/n8n start >> "$work/$name.log" 2>&1 & local pid=$!
  for _ in $(seq 90); do curl -fsS -m 3 http://127.0.0.1:5678/healthz/readiness >/dev/null 2>&1 && { up=yes; break; }; kill -0 $pid 2>/dev/null || break; sleep 2; done; sleep 5
  get() { curl -sS -m 20 -o "$work/body" -w '%{http_code}' "$@" 2>/dev/null || true; echo " $(head -c 200 "$work/body" 2>/dev/null | tr '\n' ' ')"; }
  say "n8n $name" "started: $up"
  if [ $up = yes ]; then
    say "n8n $name, open webhook" "$(get http://127.0.0.1:5678/webhook/open)"
    say "n8n $name, right header" "$(get -H 'X-Made-Up: right' http://127.0.0.1:5678/webhook/locked)"
    say "n8n $name, wrong header" "$(get -H 'X-Made-Up: wrong' http://127.0.0.1:5678/webhook/locked)"
    say "n8n $name, no header" "$(get http://127.0.0.1:5678/webhook/locked)"
  fi
  kill $pid 2>/dev/null || true; wait $pid 2>/dev/null || true
  say "n8n $name, log" "$(grep -m1 -E 'is not a function|rror' "$work/$name.log" | cut -c1-250 || true)"; block "n8n, $name" "$work/$name.log" 80
  [ $up = yes ]
}
# without install scripts: a module for Kafka does not build on Node 26 either; only the database needs its script
setup its-npm npm; case=its-npm; try its-npm || true
case $1 in 27*)
  file=$(find "$work/app/node_modules" -path '*n8n-nodes-base/dist/nodes/Webhook/utils.js' | head -1); grep -n 'headers.hasOwnProperty' "$file"
  sed -i 's/headers\.hasOwnProperty(headerName)/Object.hasOwn(headers, headerName)/' "$file"; try "$case-repaired" || true;;
esac
