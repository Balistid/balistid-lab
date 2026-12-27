# Existing tool: none needed: it runs the commands of a text one by one and prints what came back
r() { local out; out=$("$@" 2>&1); local code=$?; echo "RESULT bash | $* | rc $code | $(echo "$out" | grep -oE 'the app starts|Cannot find module|NODE_ENV=[a-z]*|got.*|EUNKNOWNCONFIG|EUSAGE|added [0-9]+ packages|v[0-9]+\.[0-9]+\.[0-9]+|Approved|bcrypt@[0-9.]+' | tr '\n' ' ' | cut -c1-120)"; }
cd "$1" || exit 0
r npx -y npm@12 ci
r npx -y npm@12 run build
r npx -y npm@12 test
r npm start
r npm install
r npm start
r npm ci
r npm start
echo "--- find"
git grep -nE '(^|[^p])npm .*(--unsafe-perm|--prod([^a-z]|$)|--build-from-source|--no-git-checks|--arch|--python|--threads| -ws|--watch|--with-deps)' | sed 's/^/RESULT bash grep | /'
git grep -lE --all-match -e 'npm' -e '--json' -e '(pack|publish|view|show|info)' | sed 's/^/RESULT bash grep json | /'
git grep -nE 'npm.{0,8}pkg.{0,6}get' | sed 's/^/RESULT bash grep pkg | /'
echo "--- replacements"
r npm run dev -- --watch
r npx -y npm@12 run dev -- --watch
r npx -y npm@12 run dev --watch
r npm run build --production
r npx -y npm@12 run build --production
echo "RESULT bash | pack | $(npm pack --json 2>/dev/null | jq -r '.[].filename') | npm 12: $(npx -y npm@12 pack --json 2>/dev/null | jq -r '.[].filename')"
echo "RESULT bash | version | $(node -p "require('./package.json').version")"
echo "--- scripts"
r npx -y npm@11 install-scripts ls
r npx -y npm@11 install-scripts approve bcrypt
r npx -y npm@12 ci
r npm start
echo "RESULT bash | own npm at the end $(npm -v)"
exit 0
