"""Tests for check.py on made-up projects."""
import os, subprocess, sys, tempfile, textwrap, unittest  # noqa: E401

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.join(HERE, "..", "check.py")
SET = "min-release-age=7\n"


def flow(node, run, key="build"):
    return f"on: push\njobs:\n  {key}:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/setup-node@v6\n        with:\n          node-version: {node}\n      - run: {run}\n"


class Check(unittest.TestCase):
    def go(self, files):
        with tempfile.TemporaryDirectory() as d:
            for p, t in {"package.json": "{}", "package-lock.json": "{}", **files}.items():
                if t is not None:
                    os.makedirs(os.path.dirname(os.path.join(d, p)), exist_ok=True)
                    with open(os.path.join(d, p), "w") as f:
                        f.write(textwrap.dedent(t))
            r = subprocess.run([sys.executable, CHECK, d], capture_output=True, text=True)
            self.assertEqual(r.stderr, "")
            return r.returncode, r.stdout

    def test_old_npm_and_a_named_package(self):
        code, out = self.go({".npmrc": SET, ".github/workflows/release.yml": flow(22, "npm install left-pad && npm i", "mac")})
        self.assertEqual(code, 1)
        self.assertIn("`npm install left-pad` with an npm older than 11.10: picks a version now", out)
        self.assertIn("release.yml (mac)", out)
        self.assertIn("`npm i` with an npm older than 11.10: nothing checks the age of what is not in the lockfile yet", out)

    def test_no_lockfile(self):
        code, out = self.go({".npmrc": SET, "package-lock.json": None, ".github/workflows/a.yml": flow(22, "npm install")})
        self.assertEqual(code, 1)
        self.assertIn("there is no lockfile", out)

    def test_npm_ci_is_a_note_and_no_failure(self):
        code, out = self.go({".npmrc": SET, ".github/workflows/a.yml": flow(22, "npm ci")})
        self.assertEqual(code, 0)
        self.assertIn("note `npm ci`", out)

    def test_new_npm(self):
        for files in ({".github/workflows/a.yml": flow(26, "npm install")}, {".github/workflows/a.yml": flow(22, "npm install -g npm@11 && npm install")}):
            code, out = self.go({".npmrc": SET, **files})
            self.assertEqual(code, 0, out)
            self.assertIn("I found no old npm", out)
            self.assertNotIn("OFF", out)

    def test_engines_stop_an_old_npm_only_with_engine_strict(self):
        for strict, code in (("engine-strict=true\n", 0), ("", 1)):
            got, out = self.go({".npmrc": SET + strict, "package.json": '{"engines": {"npm": ">=11.10.0"}}', ".nvmrc": "22\n", ".github/workflows/a.yml": flow(22, "npm install")})
            self.assertEqual(got, code, out)
        for wants in (">=10", ">=11.5", "^10 || ^11.10", "11"):
            got, out = self.go({".npmrc": SET + "engine-strict=true\n", "package.json": '{"engines": {"npm": "%s"}}' % wants, ".github/workflows/a.yml": flow(22, "npm install")})
            self.assertEqual(got, 1, wants)
        got, out = self.go({".npmrc": SET + "engine-strict=true\n", "package.json": '{"engines": {"npm": ">=11.10.0"}}', ".github/workflows/a.yml": flow(22, "npm install --engine-strict=false")})
        self.assertEqual(got, 1, out)

    def test_version_file(self):
        code, out = self.go({".npmrc": SET, ".nvmrc": "v22.23.3\n"})
        self.assertEqual(code, 1)
        self.assertIn(".nvmrc names a version with an npm older", out)
        self.assertEqual(self.go({".npmrc": SET, ".nvmrc": "26\n"})[0], 0)

    def test_other_files_that_name_a_version(self):
        for name, text in ((".tool-versions", "nodejs 22.1.0\n"), ("mise.toml", '[tools]\nnode = "22"\n'), ("package.json", '{"volta": {"node": "22.1.0"}}'),
                           ("Dockerfile", "FROM node:22\nCOPY . .\nRUN npm install\n")):
            code, out = self.go({".npmrc": SET, name: text})
            self.assertEqual(code, 1, name + out)
            self.assertIn(name, out)
        code, out = self.go({".npmrc": SET, "Dockerfile": "FROM node:22\nRUN npm ci\n"})
        self.assertEqual(code, 0)
        self.assertIn("note `npm ci`", out)

    def test_it_never_promises_that_all_is_fine(self):
        code, out = self.go({".npmrc": SET})
        self.assertEqual(code, 0)
        self.assertIn("It does not prove that the rest is protected", out)

    def test_pnpm_needs_its_own_line(self):
        base = {".npmrc": SET, "package-lock.json": None, "pnpm-lock.yaml": ""}
        code, out = self.go(base)
        self.assertEqual(code, 1)
        self.assertIn("It needs minimumReleaseAge in pnpm-workspace.yaml", out)
        self.assertEqual(self.go({**base, "pnpm-workspace.yaml": "minimumReleaseAge: 10080\n"})[0], 0)

    def test_setting_in_a_workflow_only(self):
        text = "env:\n  NPM_CONFIG_MIN_RELEASE_AGE: 7\n" + flow(22, "npm install")
        code, out = self.go({".github/workflows/a.yml": text})
        self.assertEqual(code, 1, out)

    def test_reusable_workflow(self):
        call = "on: push\njobs:\n  x:\n    uses: ./.github/workflows/b.yml\n    with:\n      node: 22\n"
        b = "on:\n  workflow_call:\n    inputs:\n      node: {default: 26}\njobs:\n  y:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/setup-node@v6\n        with: {node-version: '${{ inputs.node }}'}\n      - run: npm install\n"
        code, out = self.go({".npmrc": SET, ".github/workflows/a.yml": call, ".github/workflows/b.yml": b})
        self.assertEqual(code, 1, out)

    def test_a_token_is_never_shown(self):
        _, out = self.go({".npmrc": "//registry.npmjs.org/:_authToken=made-up-token\n" + SET, ".nvmrc": "22\n"})
        self.assertNotIn("made-up-token", out)

    def test_old_npm_in_places_that_are_easy_to_miss(self):
        two = "on: push\njobs:\n  new:\n    runs-on: ubuntu-latest\n    steps:\n      - run: npm ci\n  old:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/setup-node@v6\n        with: {node-version: 22}\n      - %s\n"
        for step, want in (("run: npm update", "OFF  `npm update`"), ("run: npx semantic-release", "note A job with an npm older"), ("uses: cypress-io/github-action@v6", "note A job with an npm older")):
            _, out = self.go({".npmrc": SET, ".github/workflows/a.yml": two % step})
            self.assertIn(want, out)
            self.assertIn("a.yml (old)", out)
        for name, run in (("docker/Dockerfile", "RUN npm install"), ("web.Dockerfile", "RUN --mount=type=cache,target=/root/.npm npm install")):
            code, out = self.go({".npmrc": SET, name: "FROM node:22\nCOPY . .\n" + run + "\n"})
            self.assertEqual(code, 1, out)
            self.assertIn(name, out)

    def test_engine_strict_switched_off_again_or_only_at_the_top(self):
        pkg = {"package.json": '{"engines": {"npm": ">=11.10.0"}}', ".github/workflows/a.yml": flow(22, "npm install")}
        for files in ({".npmrc": SET + "engine-strict=true\nengine-strict=false\n"}, {".npmrc": SET + "engine-strict=true\n", "web/.npmrc": SET}):
            self.assertEqual(self.go({**pkg, **files})[0], 1, files)

    def test_pnpm_switched_off_or_too_old(self):
        base = {".npmrc": SET, "package-lock.json": None, "pnpm-lock.yaml": ""}
        self.assertEqual(self.go({**base, "pnpm-workspace.yaml": "minimumReleaseAge: 0\n"})[0], 1)
        code, out = self.go({**base, "pnpm-workspace.yaml": "minimumReleaseAge: 10080\n", "package.json": '{"packageManager": "pnpm@10.15.1"}'})
        self.assertEqual(code, 1)
        self.assertIn("Before 10.16", out)

    def test_odd_files_do_not_hide_the_others(self):
        code, out = self.go({".npmrc": SET, ".github/workflows/a.yml": "jobs: [", ".github/workflows/b.yml": "on: push\njobs:\n  x:\n    runs-on: []\n    steps: []\n", ".github/workflows/c.yml": flow(22, "npm install")})
        self.assertEqual(code, 1)
        self.assertIn("c.yml (build)", out)
        self.assertIn("?    I cannot tell the npm in all of these:\n       a.yml\n       b.yml", out)

    def test_links(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as away:
            with open(os.path.join(away, "v"), "w") as f:
                f.write("22\n")
            with open(os.path.join(d, ".npmrc"), "w") as f:
                f.write(SET)
            os.symlink(os.path.join(away, "v"), os.path.join(d, ".nvmrc"))
            os.symlink("nowhere", os.path.join(d, ".node-version"))
            r = subprocess.run([sys.executable, CHECK, d], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_no_setting(self):
        code, out = self.go({".nvmrc": "22\n"})
        self.assertEqual(code, 0)
        self.assertIn("No min-release-age", out)


if __name__ == "__main__":
    unittest.main()
