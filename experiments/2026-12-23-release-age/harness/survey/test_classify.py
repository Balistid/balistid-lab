# Existing tool: none found (searched GitHub and the web for a count of projects whose npm ignores min-release-age, 2026-12-23)
"""Tests for classify.py on made-up repositories. Run: python3 -I test_classify.py; it needs nodejs.org's index.json as data/node-index.json, like classify.py"""
import json, os, sys, textwrap, unittest  # noqa: E401
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import classify as C  # noqa: E402

PKG = '{"name":"x"}'


def repo(wf=None, **files):
    f = {".npmrc": "min-release-age=7\n", "package.json": PKG, "package-lock.json": None}
    f.update({k.replace("__", "/"): v for k, v in files.items()})
    if wf is not None:
        for i, w in enumerate(wf if isinstance(wf, list) else [wf]):
            f[f".github/workflows/w{i}.yml"] = textwrap.dedent(w)
    return {k: v for k, v in f.items()}


def job(steps, extra="", runs="ubuntu-latest", head=""):
    body = textwrap.indent(textwrap.dedent(steps).strip("\n"), "      ")
    ex = textwrap.indent(textwrap.dedent(extra).strip("\n"), "    ")
    return f"on: push\n{head}jobs:\n  a:\n    runs-on: {runs}\n{ex}\n    steps:\n{body}\n"


def setup(v, key="node-version"):
    return f"- uses: actions/setup-node@v4\n  with:\n    {key}: {v}\n"


CI = "- run: npm ci\n"
INS = "- run: npm install\n"


class T(unittest.TestCase):
    def check(self, files, cls, **want):
        r = C.classify(files)
        self.assertEqual(r["class"], cls, r)
        for k, v in want.items():
            self.assertEqual(r[k], v, r)
        return r

    def test_line(self):
        self.assertEqual(C.age_line("min-release-age=7"), "active")
        self.assertEqual(C.age_line(" min-release-age = 3 # why"), "active")
        self.assertEqual(C.age_line("min-release-age=0"), "zero")
        self.assertEqual(C.age_line("# min-release-age=7"), "commented")
        self.assertEqual(C.age_line(";min-release-age=7"), "commented")
        self.assertEqual(C.age_line("minimum-release-age=1440"), "pnpm-key")
        self.assertEqual(C.age_line("min-release-age=7d"), "not-a-number")
        self.assertEqual(C.age_line("min-release-age=7\nmin-release-age=0"), "zero")
        self.assertEqual(C.age_line("save-exact=true"), "none")

    def test_filter_drops_secrets(self):
        t = "//registry.npmjs.org/:_authToken=npm_abcdefghij\nmin-release-age=7\n_auth=zzz\n"
        self.assertEqual(C.filter_npmrc(t), "min-release-age=7\n")

    def test_floating_and_exact(self):
        self.check(repo(job(setup("22") + CI)), "IGNORES", ci_only=True, source="workflow")
        self.check(repo(job(setup("'22.x'") + INS)), "IGNORES", ci_only=False)
        self.check(repo(job(setup("24") + CI)), "APPLIES")
        self.check(repo(job(setup("24.0.0") + CI)), "IGNORES")
        self.check(repo(job(setup("'lts/*'") + CI)), "APPLIES")
        self.check(repo(job(setup("lts/jod") + CI)), "IGNORES")
        self.check(repo(job(setup("latest") + CI)), "APPLIES")
        self.check(repo(job(setup("'>=18'") + CI)), "APPLIES")
        self.check(repo(job(setup("'^20.0.0 || ^22.0.0'") + CI)), "IGNORES")
        self.check(repo(job(setup("${{ vars.NODE }}") + CI)), "UNKNOWN")

    def test_matrix(self):
        strat = "strategy:\n  matrix:\n    node: [20, 24]\n"
        self.check(repo(job(setup("${{ matrix.node }}") + CI, strat)), "SOME")
        strat = "strategy:\n  matrix:\n    node: [20, 22]\n"
        self.check(repo(job(setup("${{ matrix.node }}") + CI, strat)), "IGNORES")
        strat = "strategy:\n  matrix:\n    include:\n      - node: 24\n      - node: 26\n"
        self.check(repo(job(setup("${{ matrix.node }}") + CI, strat)), "APPLIES")
        strat = "strategy:\n  matrix: ${{ fromJSON(needs.x.outputs.m) }}\n"
        self.check(repo(job(setup("${{ matrix.node }}") + CI, strat)), "UNKNOWN")

    def test_env(self):
        self.check(repo(job(setup("${{ env.NODE }}") + CI, head="env:\n  NODE: 20\n")), "IGNORES")

    def test_version_file(self):
        j = job(setup(".nvmrc", "node-version-file") + CI)
        self.check(repo(j, **{".nvmrc": "v22\n"}), "IGNORES")
        self.check(repo(j, **{".nvmrc": "lts/*\n"}), "APPLIES")
        j = job(setup("package.json", "node-version-file") + CI)
        self.check(repo(j, **{"package.json": '{"engines":{"node":">=20"},"volta":{"node":"20.11.0"}}'}), "IGNORES")
        self.check(repo(j, **{"package.json": '{"engines":{"node":"24.x"}}'}), "APPLIES")
        self.check(repo(job(setup(".node-version", "node-version-file") + CI)), "UNKNOWN")
        j = job(setup(".tool-versions", "node-version-file") + CI)
        self.check(repo(j, **{".tool-versions": "nodejs 22.14.0\n"}), "IGNORES")

    def test_no_setup_uses_runner(self):
        self.check(repo(job(CI)), "APPLIES")
        self.check(repo(job(CI, runs="ubuntu-24.04")), "IGNORES")
        self.check(repo(job("- uses: actions/setup-node@v4\n" + CI, runs="ubuntu-22.04")), "IGNORES")
        self.check(repo(job(CI, runs="self-hosted")), "UNKNOWN")
        strat = "strategy:\n  matrix:\n    os: [ubuntu-latest, windows-latest]\n"
        self.check(repo(job(CI, strat, runs="${{ matrix.os }}")), "SOME")

    def test_no_install(self):
        self.check(repo(job(setup("22") + "- run: npm run lint\n- run: npm install -g vercel\n- run: echo npm ci\n")), "UNKNOWN")
        self.check(repo(job("- run: npm test\n"), **{".nvmrc": "22"}), "IGNORES", source="fallback")

    def test_upgrade(self):
        up = "- run: npm i -g npm@latest\n"
        self.check(repo(job(setup("22") + up + CI)), "APPLIES")
        self.check(repo(job(setup("22") + CI + up)), "IGNORES")
        self.check(repo(job(setup("22") + "- run: npm install -g npm@11 && npm ci\n")), "APPLIES")
        self.check(repo(job(setup("24") + "- run: npm install -g npm@10\n" + CI)), "IGNORES")
        self.check(repo(job(up + setup("22") + CI)), "IGNORES")
        self.check(repo(job(setup("22") + "- run: npm i -g npm@$NPMV\n" + CI)), "UNKNOWN")
        self.check(repo(job(setup("22") + "- run: npm i -g npm@latest\n  if: matrix.x\n" + CI)), "UNKNOWN")
        self.check(repo(job(setup("22") + "- run: npx -y npm@11.12.0 ci\n")), "APPLIES")

    def test_corepack(self):
        pk = {"package.json": '{"packageManager":"npm@11.12.0"}'}
        self.check(repo(job(setup("22") + "- run: corepack enable\n" + CI), **pk), "IGNORES")
        self.check(repo(job(setup("22") + "- run: corepack enable npm\n" + CI), **pk), "APPLIES")
        self.check(repo(job(setup("22") + "- run: corepack npm ci\n"), **pk), "APPLIES")
        self.check(repo(job(setup("24") + "- run: corepack enable npm\n" + CI), **{"package.json": '{"packageManager":"npm@10.8.0"}'}), "IGNORES")
        self.check(repo(job(setup("22") + CI), **pk), "IGNORES")

    def test_container(self):
        self.check(repo(job(CI, "container: node:22-alpine")), "IGNORES")
        self.check(repo(job(CI, "container:\n  image: node:24")), "APPLIES")
        self.check(repo(job(CI, "container: mcr.microsoft.com/playwright:v1.50.0")), "UNKNOWN")

    def test_composite_and_reusable(self):
        act = "runs:\n  using: composite\n  steps:\n    - uses: actions/setup-node@v4\n      with:\n        node-version: ${{ inputs.v }}\n    - run: npm ci\n      shell: bash\ninputs:\n  v:\n    default: '20'\n"
        j = job("- uses: ./.github/actions/s\n")
        self.check(repo(j, **{".github__actions__s__action.yml": act}), "IGNORES")
        j2 = job("- uses: ./.github/actions/s\n  with:\n    v: 24\n")
        self.check(repo(j2, **{".github__actions__s__action.yml": act}), "APPLIES")
        self.check(repo(job("- uses: ./.github/actions/s\n" + CI)), "UNKNOWN")
        self.check(repo(job("- uses: acme/setup-env@v1\n" + CI)), "UNKNOWN")
        self.check(repo(job("- uses: acme/setup-env@v1\n" + setup("24") + CI)), "APPLIES")
        ext = "on: push\njobs:\n  a:\n    uses: acme/shared/.github/workflows/node-ci.yml@v1\n"
        self.check(repo(ext), "UNKNOWN")
        called = "on: workflow_call\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/setup-node@v4\n        with:\n          node-version: ${{ inputs.node }}\n      - run: npm ci\n"
        called = called.replace("on: workflow_call\n", "on:\n  workflow_call:\n    inputs:\n      node:\n        default: 20\n")
        caller = "on: push\njobs:\n  b:\n    uses: ./.github/workflows/w1.yml\n    with:\n      node: 24\n"
        self.check(repo([caller, called]), "APPLIES")
        self.check(repo([ext, job(setup("22") + CI)]), "UNKNOWN", known_ignoring=True)
        self.check(repo([ext, job(setup("22") + CI), job(setup("24") + CI)]), "SOME")

    def test_install_wrappers(self):
        self.check(repo(job(setup("22") + "- uses: bahmutov/npm-install@v1\n")), "IGNORES")
        self.check(repo(job(setup("22") + "- uses: nick-fields/retry@v3\n  with:\n    command: npm ci\n")), "IGNORES")
        self.check(repo(job(setup("22") + "- run: |\n    # npm install -g npm@latest\n    cd web && \\\n      npm ci\n")), "IGNORES")
        self.check(repo(job("- run: |\n    nvm install 20\n    npm ci\n")), "IGNORES")

    def test_fallback(self):
        self.check(repo(None, **{".nvmrc": "24"}), "APPLIES", source="fallback")
        self.check(repo(None, Dockerfile="FROM node:22-slim\nRUN npm ci\n"), "IGNORES")
        self.check(repo(None, Dockerfile="FROM node:22\nRUN npm i -g npm@latest\nRUN npm ci\n"), "APPLIES")
        self.check(repo(None, Dockerfile="FROM node:22\nRUN npm ci\n", **{".nvmrc": "24"}), "SOME")
        self.check(repo(None, **{"package.json": '{"volta":{"node":"20.0.0","npm":"11.12.0"}}'}), "APPLIES")
        self.check(repo(None, **{".tool-versions": "nodejs 20.1.0"}), "IGNORES")
        self.check(repo(None, **{"package.json": '{"engines":{"node":">=20"}}'}), "UNKNOWN")

    def test_not_npm(self):
        f = repo(job(setup("22") + "- run: pnpm install\n"), **{"pnpm-lock.yaml": None})
        del f["package-lock.json"]
        self.check(f, "NOT NPM", tool="pnpm")
        f = repo(None, **{"bun.lock": None})
        del f["package-lock.json"]
        self.check(f, "NOT NPM", tool="bun")
        f = repo(None, **{"package.json": '{"packageManager":"yarn@4.1.0"}'})
        del f["package-lock.json"]
        self.check(f, "NOT NPM", tool="yarn")
        self.check(repo(job(setup("22") + CI), **{"pnpm-lock.yaml": None}), "IGNORES")
        self.check(repo(job("- run: yarn --frozen-lockfile\n"), **{"yarn.lock": None}), "NOT NPM", tool="yarn")

    def test_found_by_hand_checks(self):
        f = repo(None, Dockerfile="FROM node:22-slim\nRUN corepack enable\nRUN pnpm i\n")
        del f["package-lock.json"]
        self.check(f, "NOT NPM", tool="pnpm")
        mise = '[tools]\nnode = "22.24.0"\nnpm = "11.21.3"\n'
        self.check(repo(job("- uses: jdx/mise-action@v2\n" + CI), **{"mise.toml": mise}), "APPLIES")
        self.check(repo(job("- uses: jdx/mise-action@v2\n" + CI), **{".tool-versions": "nodejs 24.1.0\nnpm 10.9.0\n"}), "IGNORES")
        self.check(repo(None, Dockerfile="FROM public.ecr.aws/docker/library/node:22\nRUN npm ci\n"), "IGNORES")

        co = "- uses: actions/checkout@v4\n  with:\n    path: me\n"
        self.check(repo(job(co + setup("me/.nvmrc", "node-version-file") + CI), **{".nvmrc": "22"}), "IGNORES")
        link = {"docs__.nvmrc": "../app/.nvmrc", "app__.nvmrc": "24"}
        self.check(repo(job(setup("docs/.nvmrc", "node-version-file") + CI), **link), "APPLIES")
        self.check(repo(job(setup("22") + "- run: npm install -g \"npm@==12.2.0\"\n" + CI)), "APPLIES")

    def test_tool_installs_do_not_make_a_pnpm_repo_npm(self):
        pk = {"package.json": '{"packageManager":"pnpm@10.0.0"}', "pnpm-lock.yaml": None}
        f = repo(job(setup("22") + "- run: npm install tar@7\n- run: pnpm install\n"), **pk)
        del f["package-lock.json"]
        self.check(f, "NOT NPM", tool="pnpm")
        self.check(repo(job(setup("22") + "- run: npm ci\n"), **pk), "IGNORES")
        self.check(repo(job(setup("22") + "- run: npm install tar@7\n")), "UNKNOWN")
        self.check(repo(job(setup("22") + "- run: npm install --prefix \"$RUNNER_TEMP/x\" tar\n")), "UNKNOWN")

    def test_only_installs_of_the_project_count(self):
        old = setup("22")
        base = job(setup("24") + CI)
        def both(run, cls="APPLIES"):
            self.current = run
            step = "- run: |\n" + "".join(f"    {l}\n" for l in run.split("\n"))
            with self.subTest(run=run):
                self.check(repo([base, job(old + step)]), cls)
        for run in ['npm install "$CONSUMER_PACKAGE"', "npm install ./pkg.tgz", "npm install ../dist", "npm i tar@7", "npm install --no-save pino@${{ matrix.v }}",
                    'npm ci --prefix "$RUNNER_TEMP/x"', "npm install --prefix /tmp/x", "npm -C ${{ runner.temp }}/x ci", 'd=$(mktemp -d)\nnpm ci --prefix "$d"',
                    'cd "$(mktemp -d)"\nnpm install', 'work="$RUNNER_TEMP/w"\nmkdir -p "$work" && cd "$work"\nnpm init -y\nnpm install', "cd /tmp/x && npm ci",
                    'tmp=$(mktemp -d)\nsmoke="$tmp/s"\npushd "$smoke"\nnpm install']:
            both(run)
        for run in ["npm install", "npm install --no-audit --no-fund", "npm install --omit dev", "npm install --audit false", "npm install > log.txt 2>&1", "npm ci --prefix web",
                    'npm ci --prefix "$GITHUB_WORKSPACE/web"', "cd web && npm install", '( cd "$(mktemp -d)" && npm i x )\nnpm ci', 'cd /tmp\ncd "$GITHUB_WORKSPACE"\nnpm ci',
                    "npm install --min-release-age 3 --loglevel error"]:
            both(run, "SOME")
        tmpwd = "- run: npm ci\n  working-directory: ${{ runner.temp }}/x\n"
        self.check(repo([base, job(old + tmpwd)]), "APPLIES")
        self.check(repo(job(old + "- run: npm install tar\n")), "UNKNOWN")
        self.check(repo(None, Dockerfile="FROM node:22\nWORKDIR /app\nRUN cd /app && npm ci\n"), "IGNORES")

    def test_old_install_rule_is_still_there_for_sensitivity(self):
        C.ANY_INSTALL = True
        try:
            self.check(repo([job(setup("24") + CI), job(setup("22") + "- run: npm i tar@7\n")]), "SOME")
        finally:
            C.ANY_INSTALL = False

    def test_vendored_setup_node(self):
        js = "runs:\n  using: node24\n  main: dist/index.js\n"
        use = "- uses: ./.github/actions/x/setup-node\n  with:\n    node-version-file: .node-version\n"
        files = {".github__actions__x__setup-node__action.yml": js, ".node-version": "26.12.1"}
        self.check(repo(job(use + CI, runs="macos-15"), **files), "APPLIES")

    def test_mise_pin_as_fallback(self):
        mise = '[tools]\nnode = "26.15.1"\n"npm:markdownlint-cli2" = "0.25.0"\n'
        self.check(repo(job("- run: mise run test\n"), **{"mise.toml": mise}), "APPLIES", source="fallback")

    def test_nested(self):
        f = repo(job(setup("22") + CI), **{"web__.npmrc": "min-release-age=7", "web__package.json": PKG})
        del f[".npmrc"]
        self.check(f, "IGNORES", nested=True)
        f = {"web/.npmrc": "min-release-age=7", "web/package.json": '{"name":"w"}', "web/package-lock.json": None, "web/.nvmrc": "24"}
        self.check(f, "APPLIES", source="fallback")


if __name__ == "__main__":
    unittest.main()
