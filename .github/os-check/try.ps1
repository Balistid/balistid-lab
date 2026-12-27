# Existing tool: none needed: it runs the commands of a text one by one and prints what came back
param($folder)
$ErrorActionPreference = 'Continue'
$shell = "ps $($PSVersionTable.PSVersion.Major).$($PSVersionTable.PSVersion.Minor)"
function Say($name, $out, $code) {
  $m = [regex]::Matches(($out | Out-String), 'the app starts|Cannot find module|NODE_ENV=[a-z]*|got[^\r\n]*|EUNKNOWNCONFIG|EUSAGE|added [0-9]+ packages|v[0-9]+\.[0-9]+\.[0-9]+|Approved|bcrypt@[0-9.]+') | ForEach-Object { $_.Value }
  Write-Output "RESULT $shell | $name | rc $code | $($m -join ' ')"
}
Set-Location $folder
$o = npx -y npm@12 ci 2>&1; Say 'npx -y npm@12 ci' $o $LASTEXITCODE
$o = npx -y npm@12 run build 2>&1; Say 'npx -y npm@12 run build' $o $LASTEXITCODE
$o = npx -y npm@12 test 2>&1; Say 'npx -y npm@12 test' $o $LASTEXITCODE
$o = npm start 2>&1; Say 'npm start' $o $LASTEXITCODE
$o = npm ci 2>&1; Say 'npm ci' $o $LASTEXITCODE
$o = npm start 2>&1; Say 'npm start' $o $LASTEXITCODE
git grep -nE '(^|[^p])npm .*(--unsafe-perm|--prod([^a-z]|$)|--build-from-source|--no-git-checks|--arch|--python|--threads| -ws|--watch|--with-deps)' | ForEach-Object { "RESULT $shell grep | $_" }
git grep -lE --all-match -e 'npm' -e '--json' -e '(pack|publish|view|show|info)' | ForEach-Object { "RESULT $shell grep json | $_" }
git grep -nE 'npm.{0,8}pkg.{0,6}get' | ForEach-Object { "RESULT $shell grep pkg | $_" }
$o = npm run dev -- --watch 2>&1; Say 'npm run dev -- --watch' $o $LASTEXITCODE
$o = npx -y npm@12 run dev -- --watch 2>&1; Say 'npx -y npm@12 run dev -- --watch' $o $LASTEXITCODE
$o = npm run build --production 2>&1; Say 'npm run build --production' $o $LASTEXITCODE
$p = npm pack --json 2>$null | jq -r '.[].filename'; Write-Output "RESULT $shell | pack | $p"
$v = node -p "require('./package.json').version"; Write-Output "RESULT $shell | version | $v"
$o = npx -y npm@11 install-scripts ls 2>&1; Say 'npx -y npm@11 install-scripts ls' $o $LASTEXITCODE
$o = npx -y npm@11 install-scripts approve bcrypt 2>&1; Say 'npx -y npm@11 install-scripts approve bcrypt' $o $LASTEXITCODE
$o = npx -y npm@12 ci 2>&1; Say 'npx -y npm@12 ci' $o $LASTEXITCODE
$o = npm start 2>&1; Say 'npm start' $o $LASTEXITCODE
exit 0
