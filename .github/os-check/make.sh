# Existing tool: npm init: it makes an empty project; this one has a compiled dependency and the lines to look for
# a made-up project: make.sh <folder>
mkdir -p "$1" && cd "$1" || exit 1
git init -q .
cat > package.json <<'J'
{"name":"made-up","version":"1.0.0","private":true,
 "scripts":{"build":"node -p \"'NODE_ENV='+process.env.NODE_ENV\"","dev":"node show.js","start":"node app.js","test":"node --version"},
 "dependencies":{"bcrypt":"5.1.1"}}
J
echo 'require("bcrypt").hashSync("x", 4); console.log("the app starts")' > app.js
echo 'console.log("got", process.argv.slice(2).join(" "))' > show.js
printf 'node_modules\n' > .gitignore
printf 'run: npm ci --prod\nrun: npm run dev --watch\nrun: npm install --production\nrun: pnpm install --prod\n' > lines.yml
printf 'sh("npm pack --json")\nsh("npm pkg get version")\n' > lines.js
npm install > install.log 2>&1
git add -A
echo "RESULT made | node $(node -v) | npm $(npm -v) | $(npm start -s 2>&1 | tail -1)"
