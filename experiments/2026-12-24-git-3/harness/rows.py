# Existing tool: stackness.dev, "Git SHA-256 repository compatibility" (https://stackness.dev/blog): tests git libraries, not everyday tools.
"""One function per row. A function does what a person would do and checks the result; Run.step raises on an error."""
import glob
import json
import os
import re
import shutil

from lib import BIN, FETCH, LOCAL, NM, NODE, PY, R, URL, Fail, NoLock, read, write

ROWS = {}
VER = {}


def row(name, arms, tool):
    def d(f):
        ROWS[name] = (f, arms, tool)
        return f

    return d


def flip(h):
    """The same hash with its last character changed: a commit that does not exist."""
    return h[:-1] + ("0" if h[-1] != "0" else "1")


# ---------------------------------------------------------------- package managers
# Each manager: write the project, install, install from the lock, where the installed MARK is, the lock file.
class PM:
    want = "two"
    env = {}
    lockname = ""

    def __init__(self, r):
        self.r = r

    def project(self, d):
        raise NotImplementedError

    def install(self, d):
        raise NotImplementedError

    def frozen(self, d):
        raise NotImplementedError

    def mark(self, d):
        raise NotImplementedError

    def locktext(self, d):
        return read(f"{d}/{self.lockname}")

    def setlock(self, d, s):
        write(f"{d}/{self.lockname}", s)

    def fresh(self, d):
        """The project as a colleague gets it from version control: sources and lock file only."""
        n = d + "x"
        os.makedirs(n)
        for f in self.files:
            shutil.copy(f"{d}/{f}", f"{n}/{f}")
        return n


JS = 'console.log(require("dep"))'


class Js(PM):
    ref = "git+" + URL + "#v1.0.0"

    def project(self, d):
        os.makedirs(d)
        write(f"{d}/package.json", json.dumps({"name": "app", "version": "1.0.0", "private": True, "dependencies": {"dep": self.ref}}, indent=2))
        self.files = ["package.json", self.lockname]

    def mark(self, d):
        return self.r.step([NODE, "-e", JS], cwd=d)[1].strip()


class Npm(Js):
    lockname = "package-lock.json"
    c = [NODE, f"{NM}/npm/bin/npm-cli.js"]
    o = ["--allow-git=all", "--no-audit", "--no-fund", "--ignore-scripts"]

    def install(self, d):
        self.r.step([*self.c, "install", *self.o], cwd=d)

    def frozen(self, d):
        self.r.step([*self.c, "ci", *self.o], cwd=d)


class Pnpm(Js):
    lockname = "pnpm-lock.yaml"
    c = [f"{NM}/@pnpm/exe.linux-x64/pnpm"]

    def install(self, d):
        self.r.step([*self.c, "install", "--ignore-scripts", "--no-frozen-lockfile"], cwd=d, CI="1")

    def frozen(self, d):
        self.r.step([*self.c, "install", "--ignore-scripts", "--frozen-lockfile"], cwd=d, CI="1")


class PnpmNew(Pnpm):
    c = ["/opt/pnpm-new/pnpm"]


class Yarn1(Js):
    lockname = "yarn.lock"
    c = [NODE, f"{NM}/yarn/bin/yarn.js"]

    def install(self, d):
        self.r.step([*self.c, "install", "--ignore-scripts", "--non-interactive"], cwd=d)

    def frozen(self, d):
        self.r.step([*self.c, "install", "--ignore-scripts", "--non-interactive", "--frozen-lockfile"], cwd=d)


class Yarn4(Js):
    lockname = "yarn.lock"
    ref = URL + "#tag=v1.0.0"
    c = [NODE, f"{NM}/@yarnpkg/cli-dist/bin/yarn.js"]

    def project(self, d):
        super().project(d)
        write(f"{d}/yarn.lock", "")
        write(f"{d}/.yarnrc.yml", 'enableTelemetry: false\nnodeLinker: node-modules\nenableScripts: false\nunsafeHttpWhitelist:\n  - "127.0.0.1"\napprovedGitRepositories:\n  - "**"\n')
        self.files.append(".yarnrc.yml")

    def install(self, d):
        self.r.step([*self.c, "install", "--no-immutable"], cwd=d, YARN_IGNORE_PATH="1")

    def frozen(self, d):
        self.r.step([*self.c, "install", "--immutable"], cwd=d, YARN_IGNORE_PATH="1")


class Bun(Js):
    lockname = "bun.lock"

    def install(self, d):
        self.r.step([f"{BIN}/bun", "install", "--ignore-scripts"], cwd=d)

    def frozen(self, d):
        self.r.step([f"{BIN}/bun", "install", "--ignore-scripts", "--frozen-lockfile"], cwd=d)


class Cargo(PM):
    lockname = "Cargo.lock"
    env = {}

    def project(self, d):
        os.makedirs(f"{d}/src")
        write(f"{d}/Cargo.toml", f'[package]\nname = "app"\nversion = "0.1.0"\nedition = "2021"\n\n[dependencies]\ndep = {{ git = "{URL}", tag = "v1.0.0" }}\n')
        write(f"{d}/src/main.rs", 'fn main() { println!("{}", dep::MARK.trim()); }\n')

    def fresh(self, d):
        n = d + "x"
        shutil.copytree(d, n, ignore=shutil.ignore_patterns("target"))
        return n

    def install(self, d):
        self.r.step(["cargo", "fetch"], cwd=d, **self.env)

    def frozen(self, d):
        self.r.step(["cargo", "fetch", "--locked"], cwd=d, **self.env)

    def mark(self, d):
        return self.r.step(["cargo", "run", "-q", "--offline"], cwd=d, **self.env)[1].strip()


class CargoCli(Cargo):
    env = {"CARGO_NET_GIT_FETCH_WITH_CLI": "true"}


class Py(PM):
    def mark(self, d):
        return self.r.step([f"{d}/.venv/bin/python", "-c", "import dep; print(dep.MARK)"], cwd=d)[1].strip()


class Pip(Py):
    """pip has no lock file by default; people use `pip freeze` for the same purpose."""

    lockname = "requirements.txt"
    files = ["requirements.txt"]
    ref = "v1.0.0"

    def project(self, d):
        os.makedirs(d)

    def pip(self, d, *a):
        if not os.path.exists(f"{d}/.venv"):
            self.r.step(["/usr/bin/python3", "-m", "venv", "--without-pip", f"{d}/.venv"])
        return self.r.step([PY, "-m", "pip", "--python", f"{d}/.venv/bin/python", "--disable-pip-version-check", *a], cwd=d, PIP_NO_INDEX="1")[1]

    def install(self, d):
        self.pip(d, "install", f"dep @ git+{URL}@{self.ref}")
        write(f"{d}/requirements.txt", self.pip(d, "freeze"))

    def frozen(self, d):
        self.pip(d, "install", "-r", "requirements.txt")


class Uv(Py):
    lockname = "uv.lock"
    files = ["pyproject.toml", "uv.lock"]
    env = {"UV_NO_INDEX": "1", "UV_PYTHON": "/usr/bin/python3", "UV_PYTHON_DOWNLOADS": "never", "UV_NO_PROGRESS": "1"}

    def project(self, d):
        os.makedirs(d)
        write(f"{d}/pyproject.toml", f'[project]\nname = "app"\nversion = "0.1.0"\nrequires-python = ">=3.12"\ndependencies = ["dep"]\n\n[tool.uv.sources]\ndep = {{ git = "{URL}", tag = "v1.0.0" }}\n')

    def install(self, d):
        self.r.step(["uv", "sync"], cwd=d, **self.env)

    def frozen(self, d):
        self.r.step(["uv", "sync", "--locked"], cwd=d, **self.env)


class Poetry(Py):
    lockname = "poetry.lock"
    files = ["pyproject.toml", "poetry.lock"]
    env = {"POETRY_VIRTUALENVS_IN_PROJECT": "true", "POETRY_NO_INTERACTION": "1", "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring"}
    c = [f"{R}/pyenv/poetry/bin/poetry"]

    def project(self, d):
        os.makedirs(d)
        write(f"{d}/pyproject.toml", f'[project]\nname = "app"\nversion = "0.1.0"\nrequires-python = ">=3.12"\ndependencies = ["dep @ git+{URL}@v1.0.0"]\n\n[tool.poetry]\npackage-mode = false\n')

    def install(self, d):
        self.r.step([*self.c, "lock"], cwd=d, **self.env)
        self.r.step([*self.c, "install"], cwd=d, **self.env)

    def frozen(self, d):
        self.r.step([*self.c, "install"], cwd=d, **self.env)


class Go(PM):
    lockname = "go.sum"
    files = ["go.mod", "go.sum", "main.go"]
    ref = "v1.0.0"
    env = {"GOPRIVATE": "example.test", "GOINSECURE": "example.test", "GOFLAGS": "-mod=mod -modcacherw", "GOPROXY": "direct", "GOTOOLCHAIN": "local", "GOTELEMETRY": "off"}

    def project(self, d):
        os.makedirs(d)
        write(f"{d}/go.mod", "module app\n\ngo 1.24\n")
        write(f"{d}/main.go", 'package main\n\nimport (\n\t"fmt"\n\n\tdep "example.test/dep.git"\n)\n\nfunc main() { fmt.Print(dep.Mark) }\n')

    def install(self, d):
        self.r.step(["go", "get", f"example.test/dep.git@{self.ref}"], cwd=d, **self.env)

    def frozen(self, d):
        self.r.step(["go", "mod", "download"], cwd=d, **self.env)

    def mark(self, d):
        return self.r.step(["go", "run", "."], cwd=d, timeout=100, **{**self.env, "GOFLAGS": "-mod=mod -modcacherw -p=8"})[1].strip()


class Bundler(PM):
    lockname = "Gemfile.lock"
    files = ["Gemfile", "Gemfile.lock"]
    c = ["ruby", "-I", f"{R}/ruby/bundler-4.1.4/lib", f"{R}/ruby/bundler-4.1.4/exe/bundle"]
    env = {"BUNDLE_PATH": "vendor/bundle", "BUNDLE_SILENCE_ROOT_WARNING": "1"}

    def __init__(self, r):
        super().__init__(r)

    def project(self, d):
        os.makedirs(d)
        write(f"{d}/Gemfile", f'gem "dep", git: "{URL}", tag: "v1.0.0"\n')

    def install(self, d):
        self.r.step([*self.c, "install"], cwd=d, **self.env)

    def frozen(self, d):
        self.r.step([*self.c, "install"], cwd=d, BUNDLE_FROZEN="true", **self.env)

    def mark(self, d):
        return self.r.step([*self.c, "exec", "ruby", "-e", 'require "dep"; puts DEP_MARK'], cwd=d, **self.env)[1].strip().splitlines()[-1]


GEM = {
    "dep.gemspec": 'Gem::Specification.new do |s|\n  s.name = "dep"\n  s.version = "1.0.0"\n  s.summary = "d"\n  s.authors = ["t"]\n  s.files = ["lib/dep.rb", "MARK"]\nend\n',
    "lib/dep.rb": 'DEP_MARK = File.read(File.expand_path("../MARK", __dir__)).strip\n',
}


class Composer(PM):
    lockname = "composer.lock"
    files = ["composer.json", "composer.lock"]

    def project(self, d):
        os.makedirs(d)
        write(f"{d}/composer.json", json.dumps({"name": "acme/app", "repositories": [{"type": "vcs", "url": URL}, {"packagist.org": False}], "require": {"acme/dep": "1.0.0"}, "config": {"secure-http": False}}, indent=2))

    def install(self, d):
        self.r.step(["composer", "update", "--no-interaction", "--no-scripts", "--no-plugins", "--no-ansi"], cwd=d)

    def frozen(self, d):
        self.r.step(["composer", "install", "--no-interaction", "--no-scripts", "--no-plugins", "--no-ansi"], cwd=d)

    def mark(self, d):
        return read(f"{d}/vendor/acme/dep/MARK").strip()


class ComposerBranch(Composer):
    """The branch instead of the tag."""

    want = "three"

    def project(self, d):
        super().project(d)
        write(f"{d}/composer.json", read(f"{d}/composer.json").replace('"1.0.0"', '"dev-main"'))


def install_row(cls):
    def f(r):
        r.extra = GEM if cls is Bundler else {}
        ids = r.serve()
        p = cls(r)
        d = f"{r.w}/app"
        p.project(d)
        p.install(d)
        m = p.mark(d)
        want = p.want
        r.check("installed the right commit", m == want, f"expected MARK {want}, got {m!r}")
        lock = p.locktext(d)
        found = sorted(set(re.findall(r"(?<![0-9a-f])[0-9a-f]{40}(?:[0-9a-f]{24})?(?![0-9a-f])", lock)))
        if cls in (Go, GoCommit):
            r.check("lock names the version", "example.test/dep.git v1.0" in lock, lock)
            if cls is GoCommit:
                r.check("pseudo-version has 12 characters of the commit", ids["three"][:12] in lock, lock)
        else:
            r.check("lock holds the full commit id", ids[want] in lock, f"commit is {ids[want]}, ids in the lock: {found}")

    return f


def lock_row(cls):
    def f(r):
        r.extra = GEM if cls is Bundler else {}
        ids = r.serve()
        p = cls(r)
        d = f"{r.w}/app"
        p.project(d)
        try:
            p.install(d)
        except Fail:
            raise NoLock
        lock = p.locktext(d)
        # 1. a colleague installs from the lock with empty caches
        d1 = p.fresh(d)
        r.home("home2")
        p.frozen(d1)
        m = p.mark(d1)
        r.check("install from the lock gives the same commit", m == "two", f"got {m!r}")
        # 2. somebody moves the tag to another commit; the lock must win or the install must stop
        r.move_tag()
        d2 = p.fresh(d1)
        r.home("home3")
        try:
            p.frozen(d2)
            m = p.mark(d2)
            r.check("moved tag: still the locked commit", m == "two", f"got {m!r} after the tag moved")
        except Fail as e:
            r.check("moved tag: refused", True, e.quote)
        # 3. the lock names a commit that does not exist
        full = ids["two"]
        if full in lock:
            d3 = p.fresh(d2)
            p.setlock(d3, lock.replace(full, flip(full)))
            r.home("home4")
            try:
                p.frozen(d3)
                m = p.mark(d3)
                r.check("unknown commit in the lock is refused", False, f"last character of the commit id changed, install succeeded and gave {m!r}")
            except Fail as e:
                r.check("unknown commit in the lock is refused", True, e.quote)

    return f


def gone_row(cls):
    """The lock names a commit that no branch or tag reaches any more (a force push), on a server that still hands it out
    on request, as GitHub and GitLab do."""

    def f(r):
        ids = r.serve()
        r.gb("tag", "-f", "v1.0.0", "other")
        p = cls(r)
        d = f"{r.w}/app"
        p.project(d)
        try:
            p.install(d)
        except Fail:
            raise NoLock
        r.check("the lock names the commit", ids["evil"] in p.locktext(d), p.locktext(d))
        r.gb("tag", "-f", "v1.0.0", "main")
        r.gb("branch", "-D", "other")
        d1 = p.fresh(d)
        r.home("home2")
        p.frozen(d1)
        m = p.mark(d1)
        r.check("installed the locked commit", m == "evil", f"got {m!r}")

    return f


class GoCommit(Go):
    want = "three"
    """go get of the full id of a commit without a tag, so that Go has to make a pseudo-version."""

    def install(self, d):
        self.ref = self.r.ids["three"]
        super().install(d)


class PipCommit(Pip):
    def install(self, d):
        self.ref = self.r.ids["two"]
        super().install(d)


for name, cls, tool in [("cargo", Cargo, "Cargo"), ("cargo-cli", CargoCli, "Cargo, git-fetch-with-cli"), ("npm", Npm, "npm"), ("pnpm", Pnpm, "pnpm"), ("pnpm-12.30.1", PnpmNew, "pnpm (newest)"), ("bundler", Bundler, "Bundler"), ("yarn1", Yarn1, "Yarn 1"), ("yarn4", Yarn4, "Yarn 4"), ("bun", Bun, "Bun"), ("pip", Pip, "pip"), ("uv", Uv, "uv"), ("poetry", Poetry, "Poetry"), ("go", Go, "Go"), ("composer", Composer, "Composer")]:
    ROWS[f"{name}.install"] = (install_row(cls), FETCH, tool)
    ROWS[f"{name}.lock"] = (lock_row(cls), FETCH, tool)
ROWS["composer.install"] = (install_row(Composer), FETCH, "Composer")
ROWS["composer.branch"] = (install_row(ComposerBranch), FETCH, "Composer")
for name, cls, tool in [("pip", Pip, "pip"), ("poetry", Poetry, "Poetry")]:  # npm and Bun fail here with SHA-1 as well
    ROWS[f"{name}.gone"] = (gone_row(cls), FETCH, tool)
ROWS["pip.commit"] = (install_row(PipCommit), FETCH, "pip")
ROWS["go.commit"] = (install_row(GoCommit), FETCH, "Go")


@row("cargo.package", LOCAL, "Cargo")
def cargo_package(r):
    p = f"{r.w}/src"
    ids = r.fixture(p)
    r.step(["cargo", "package", "--no-verify", "--offline"], cwd=p, CARGO_TARGET_DIR=f"{r.w}/t")
    r.step(["tar", "-xzf", f"{r.w}/t/package/dep-1.0.0.crate", "-C", r.w])
    info = f"{r.w}/dep-1.0.0/.cargo_vcs_info.json"
    ok = os.path.exists(info)
    r.check("the crate records the commit", ok and ids["three"] in read(info), read(info) if ok else "no .cargo_vcs_info.json in the crate, and no message about it")


@row("cargo.package-dirty", LOCAL, "Cargo")
def cargo_package_dirty(r):
    """cargo package must refuse uncommitted changes unless --allow-dirty is given."""
    p = f"{r.w}/src"
    r.fixture(p)
    write(f"{p}/MARK", "not committed\n")
    code, o = r.step(["cargo", "package", "--no-verify", "--offline"], cwd=p, must=False, CARGO_TARGET_DIR=f"{r.w}/t")
    r.check("uncommitted changes are refused", code != 0 and "allow-dirty" in o, f"exit {code}, packaged without a word about the uncommitted file: {o[-200:]}")


@row("go.stamp", LOCAL, "Go")
def go_stamp(r):
    p = f"{r.w}/src"
    r.fixture(p)
    write(f"{p}/dep.go", "package main\n\nfunc main() {}\n")
    h = r.commit(p, "main", 5)
    r.step(["go", "build", "-o", f"{r.w}/app", "."], cwd=p, timeout=100, GOTOOLCHAIN="local", GOFLAGS="-p=8", GOPROXY="off")
    _, o = r.step(["go", "version", "-m", f"{r.w}/app"])
    r.check("binary records the commit", f"vcs.revision={h}" in o, o[-300:])


@row("setuptools-scm.version", LOCAL, "setuptools-scm")
def scm(r):
    p = f"{r.w}/src"
    ids = r.fixture(p)
    write(f"{p}/pyproject.toml", '[build-system]\nrequires = ["setuptools", "setuptools-scm"]\nbuild-backend = "setuptools.build_meta"\n\n[project]\nname = "dep"\ndynamic = ["version"]\n\n[tool.setuptools_scm]\n\n[tool.setuptools]\npy-modules = []\n')
    r.commit(p, "scm", 5)
    h = r.g(p, "rev-parse", "HEAD")
    _, o = r.step([PY, "-m", "setuptools_scm"], cwd=p)
    v = o.strip().splitlines()[-1]
    m = re.fullmatch(r"1\.0\.1\.dev2\+g([0-9a-f]+)", v)
    r.check("version counts from the tag and names HEAD", m and h.startswith(m.group(1)), f"{v} HEAD={h}")
    r.step([PY, "-m", "pip", "wheel", "--no-build-isolation", "--no-index", "--no-deps", "-w", r.w, f"git+file://{p}"], cwd=r.w)
    w = [os.path.basename(x) for x in glob.glob(f"{r.w}/*.whl")]
    r.check("wheel built from git+file has the same version", w and m and w[0].startswith(f"dep-1.0.1.dev2+g{h[:7]}"), str(w))


# ---------------------------------------------------------------- pre-commit
PC = [f"{R}/pyenv/precommit/bin/pre-commit"]


@row("composer.bare", ["sha1", "nowexpl", "git3", "git3expl", "git3bare"], "Composer")
def composer_bare(r):
    """Verbose copy of composer.install: which git command fails under safe.bareRepository=explicit?"""
    r.serve()
    p = Composer(r)
    d = f"{r.w}/app"
    p.project(d)
    code, o = r.step(["composer", "update", "--no-interaction", "--no-scripts", "--no-plugins", "--no-ansi", "-vvv"], cwd=d, must=False)
    if code != 0:
        flat = re.sub(r"\s*\n\s*", " ", o)
        raise Fail("CONFUSING ERROR", r.short(" ".join(re.findall(r"Executing command[^:]*: 'git' [^\n]*", o)[-3:]) + " // " + " ".join(re.findall(r"Failed to execute git.{0,330}", flat)[:1])))
    r.check("installed", p.mark(d) == "two")


@row("pre-commit.hookrepo", FETCH, "pre-commit")
def precommit_hook(r):
    ids = r.serve()
    p = f"{r.w}/proj"
    r.init(p, "sha1", "2.98")
    write(f"{p}/.pre-commit-config.yaml", f"repos:\n- repo: {URL}\n  rev: v1.0.0\n  hooks:\n  - id: mark\n")
    r.commit(p, "c", 1)
    _, o = r.step([*PC, "run", "-a"], cwd=p)
    r.check("hook of the tagged commit ran", re.search(r"^two$", o, re.M), o[-200:])
    r.step([*PC, "autoupdate", "--freeze"], cwd=p)
    c = read(f"{p}/.pre-commit-config.yaml")
    r.check("autoupdate --freeze writes the full commit id", ids["two"] in c, c)
    r.home("home2")
    _, o = r.step([*PC, "run", "-a"], cwd=p)
    r.check("hook runs from the frozen commit", re.search(r"^two$", o, re.M), o[-200:])


@row("pre-commit.push-delete", LOCAL, "pre-commit")
def precommit_project(r):
    """Commit and push from a project with pre-commit and pre-push hooks, then delete the pushed branch."""
    p = f"{r.w}/src"
    r.fixture(p)
    write(f"{p}/.pre-commit-config.yaml", "repos:\n- repo: local\n  hooks:\n  - id: l\n    name: l\n    entry: grep -q three\n    language: system\n    files: ^MARK$\n    stages: [pre-commit, pre-push]\n")
    r.step([*PC, "install", "-t", "pre-commit", "-t", "pre-push"], cwd=p)
    r.commit(p, "config", 5)
    b = f"{r.w}/remote.git"
    r.step(["git", "clone", "-q", "--bare", p, b], git=r.user_git)
    r.g(p, "remote", "add", "origin", b)
    r.g(p, "checkout", "-q", "-b", "new", git=r.user_git)
    write(f"{p}/MARK", "three!\n")
    r.commit(p, "n", 6)
    r.g(p, "push", "-q", "origin", "new", git=r.user_git)
    r.check("push of a new branch arrived", "refs/heads/new" in r.g(p, "ls-remote", "origin", git=r.user_git))
    r.g(p, "push", "-q", "origin", "--delete", "new", git=r.user_git)
    r.check("deletion arrived", "refs/heads/new" not in r.g(p, "ls-remote", "origin", git=r.user_git))


# ---------------------------------------------------------------- git itself
def look(r, p, git):
    ids = r.ids
    write(f"{p}/MARK", "changed\n")
    r.check("status", "MARK" in r.g(p, "status", "--short", git=git))
    r.check("log", r.g(p, "log", "--format=%H", git=git).split() == [ids["three"], ids["two"], ids["one"]])
    r.check("diff", "+changed" in r.g(p, "diff", git=git) and "+two" in r.g(p, "show", "v1.0.0", git=git))


@row("git.look", LOCAL, "git")
def git_look(r):
    r.fixture(f"{r.w}/src")
    look(r, f"{r.w}/src", r.user_git)


def old(v):
    def f(r):
        r.serve() if r.maker == "2.98" else r.fixture(f"{r.w}/src")
        look(r, f"{r.w}/src", v)
        r.g(f"{r.w}/src", "commit", "-qam", "by the old git", git=v)
        r.check("new git accepts the old git's commit", r.g(f"{r.w}/src", "fsck", "--no-progress", must=False) is not None and r.steps[-1]["exit"] == 0)
        if r.srv:
            r.step(["git", "clone", "-q", URL, f"{r.w}/c"], git=v)
            r.check("clone", r.g(f"{r.w}/c", "rev-parse", "HEAD", git=v) == r.ids["three"])

    return f


ROWS["git.2.43"] = (old("2.43"), LOCAL, "git 2.43.0 (Ubuntu 24.04)")
ROWS["git.2.34"] = (old("2.34"), LOCAL, "git 2.34.1 (Ubuntu 22.04)")


@row("git.clone", FETCH, "git")
def git_clone(r):
    ids = r.serve()
    c = f"{r.w}/c"
    r.step(["git", "clone", "-q", URL, c])
    r.check("clone keeps the format", r.g(c, "rev-parse", "--show-object-format", git=r.user_git) == r.fmt)
    r.step(["git", "clone", "-q", "--depth", "1", "--branch", "v1.0.0", URL, f"{r.w}/s"])
    r.check("shallow clone of a tag", r.g(f"{r.w}/s", "rev-parse", "HEAD", git=r.user_git) == ids["two"])
    r.gb("branch", "later", "other")
    r.g(c, "fetch", "-q", "origin", git=r.user_git)
    r.check("fetch", r.g(c, "rev-parse", "origin/later", git=r.user_git) == ids["evil"])


@row("git.initfetch", FETCH, "git")
def git_initfetch(r):
    """What scripts and CI jobs do: git init, then git fetch."""
    ids = r.serve()
    d = f"{r.w}/i"
    r.step(["git", "init", "-q", d])
    r.g(d, "fetch", "-q", URL, "v1.0.0", git=r.user_git)
    r.check("fetched", r.g(d, "rev-parse", "FETCH_HEAD", git=r.user_git) == ids["two"])


@row("git.firstpush", FETCH, "git")
def git_firstpush(r):
    """git init, first commit, push to an empty repository that somebody created on the server in the arm's format."""
    b = f"{r.w}/empty.git"
    r.step(["git", "init", "-q", "--bare", f"--object-format={r.fmt}", b], git="2.98")
    d = f"{r.w}/new"
    r.step(["git", "init", "-q", d])
    write(f"{d}/a", "a\n")
    r.commit(d, "a", 1)
    r.g(d, "push", "-q", b, "main", git=r.user_git)
    r.check("pushed", r.g(b, "rev-parse", "main") == r.g(d, "rev-parse", "HEAD"))


@row("git.submodule", FETCH, "git")
def git_submodule(r):
    """An ordinary SHA-1 project adds the test repository as a submodule."""
    ids = r.serve()
    p = f"{r.w}/super"
    r.fixture(p, "sha1", "2.98")
    r.g(p, "submodule", "--quiet", "add", URL, "sub", git=r.user_git)
    h = r.commit(p, "sub", 5)
    r.ids = ids
    r.check("submodule points to the commit", ids["three"] in r.g(p, "ls-tree", h), r.g(p, "ls-tree", h, "sub"))
    r.step(["git", "clone", "-q", "--recurse-submodules", p, f"{r.w}/c2"])
    r.check("recursive clone has the submodule", os.path.exists(f"{r.w}/c2/sub/MARK"), "sub is empty")


@row("git.submodule-old", ["sha1", "sha256"], "git 2.43.0 (Ubuntu 24.04)")
def git_submodule_old(r):
    r.user_git = "2.43"
    git_submodule(r)


@row("git.worktree-bundle", LOCAL, "git")
def git_wt(r):
    p = f"{r.w}/src"
    ids = r.fixture(p)
    r.g(p, "worktree", "add", "-q", f"{r.w}/wt", "other", git=r.user_git)
    r.check("worktree", read(f"{r.w}/wt/MARK") == "evil\n")
    r.g(p, "bundle", "create", "-q", f"{r.w}/b", "main", git=r.user_git)
    r.step(["git", "clone", "-q", "-b", "main", f"{r.w}/b", f"{r.w}/fromb"])
    r.check("clone from a bundle", r.g(f"{r.w}/fromb", "rev-parse", "HEAD", git=r.user_git) == ids["three"])


@row("git.pin", ["sha1"], "git 3.0 preview")
def git_pin(r):
    """Does the advice work? Plain `git init` by the 3.0 preview under each way to pin."""
    r.user_git = "3pre"
    r.step(["git", "init", "-q", f"{r.w}/a"])
    f = lambda d: (r.g(d, "rev-parse", "--show-object-format", git="3pre"), r.g(d, "rev-parse", "--show-ref-format", git="3pre"))
    r.check("no pin: sha256 and reftable", f(f"{r.w}/a") == ("sha256", "reftable"), f(f"{r.w}/a"))
    r.step(["git", "init", "-q", f"{r.w}/e"], GIT_DEFAULT_HASH="sha1")
    r.check("GIT_DEFAULT_HASH=sha1", f(f"{r.w}/e")[0] == "sha1", f(f"{r.w}/e"))
    r.step(["git", "config", "--global", "init.defaultObjectFormat", "sha1"])
    r.step(["git", "init", "-q", f"{r.w}/b"])
    r.check("init.defaultObjectFormat=sha1", f(f"{r.w}/b") == ("sha1", "reftable"), f(f"{r.w}/b"))
    r.step(["git", "config", "--global", "init.defaultRefFormat", "files"])
    r.step(["git", "init", "-q", f"{r.w}/c"])
    r.check("and init.defaultRefFormat=files", f(f"{r.w}/c") == ("sha1", "files"), f(f"{r.w}/c"))


# ---------------------------------------------------------------- terminal programs and prompts
def dirty(r):
    p = f"{r.w}/src"
    ids = r.fixture(p)
    write(f"{p}/MARK", "changed\n")
    return p, ids


BADSCREEN = re.compile(r"(^|\W)(error|fatal|panic|invalid|unable|unknown)\b[^\n]{0,120}", re.I)


def screen_ok(r, name, shot, *want):
    miss = [w for w in want if w not in shot]
    bad = BADSCREEN.search(shot)
    if miss and bad:
        raise Fail("CLEAR ERROR" if re.search(r"sha-?256|object.?format", r.short(shot), re.I) else "CONFUSING ERROR", f"{name}: " + bad.group(0).strip())
    r.check(name, not miss, f"missing on screen: {miss}")


@row("lazygit.look", LOCAL, "lazygit")
def lazygit(r):
    p, ids = dirty(r)
    os.makedirs(f"{r.h}/.config/lazygit", exist_ok=True)
    write(f"{r.h}/.config/lazygit/config.yml", "disableStartupPopups: true\nupdate:\n  method: never\ngui:\n  nerdFontsVersion: ''\n")
    s = r.tui([f"{BIN}/lazygit"], p, ["4", "j", ">"], "lazygit", XDG_CONFIG_HOME=f"{r.h}/.config")
    screen_ok(r, "changed file and its diff", s[0], "MARK", "+changed")
    screen_ok(r, "diff of the newest commit", s[1], "fix: three", "+three")
    screen_ok(r, "diff of the second commit", s[2], "+two")
    screen_ok(r, "diff of the first commit", s[3], "feat: one")


@row("lazygit.first-commit", LOCAL, "lazygit")
def lazygit_first(r):
    """Opens the file list of the very first commit (lazygit issue 5434: it compares with SHA-1's empty tree)."""
    p, ids = dirty(r)
    os.makedirs(f"{r.h}/.config/lazygit", exist_ok=True)
    write(f"{r.h}/.config/lazygit/config.yml", "disableStartupPopups: true\nupdate:\n  method: never\n")
    s = r.tui([f"{BIN}/lazygit"], p, ["4", ">", "\r", "j", "j"], "lazygit", XDG_CONFIG_HOME=f"{r.h}/.config")
    seen = "\n".join(s[3:])
    screen_ok(r, "files of the first commit", seen, "Diff files", "A MARK")


@row("lazygit.commit", LOCAL, "lazygit")
def lazygit_stage(r):
    p, ids = dirty(r)
    os.makedirs(f"{r.h}/.config/lazygit", exist_ok=True)
    write(f"{r.h}/.config/lazygit/config.yml", "disableStartupPopups: true\nupdate:\n  method: never\n")
    r.tui([f"{BIN}/lazygit"], p, ["2", " ", "c", "from lazygit", "\r"], "lazygit", XDG_CONFIG_HOME=f"{r.h}/.config")
    r.check("stage and commit from lazygit", r.g(p, "log", "-1", "--format=%s") == "from lazygit", r.g(p, "status", "--short") + r.g(p, "log", "-1", "--format=%s"))


@row("tig.look", LOCAL, "tig")
def tig(r):
    p, ids = dirty(r)
    s = r.tui([f"{BIN}/tig"], p, ["j", "\r"], "tig")
    screen_ok(r, "history", s[0], "fix: three", "feat: two", "feat: one")
    screen_ok(r, "diff of a commit", s[2], "+three")
    r.check("the diff view names the commit", f"commit {ids['three']}" in s[2], "")
    bar = re.search(r"\[main\] ([0-9a-f]+) - commit", s[2])
    r.check("the status bar shows the full commit id", bar and bar.group(1) == ids["three"], f"shown {bar and bar.group(1)}, commit is {ids['three']}")


@row("tig.status", LOCAL, "tig")
def tig_status(r):
    p, ids = dirty(r)
    s = r.tui([f"{BIN}/tig", "status"], p, ["j", "j", "j", "u"], "tig")
    screen_ok(r, "status view", s[0], "MARK")
    r.check("staging with u", r.g(p, "diff", "--cached", "--name-only") == "MARK", r.g(p, "status", "--short"))


@row("tig.blame", LOCAL, "tig")
def tig_blame(r):
    p, ids = dirty(r)
    s = r.tui([f"{BIN}/tig", "blame", "dep.go"], p, ["\r"], "tig")
    screen_ok(r, "blame view", s[0], "package dep")
    screen_ok(r, "commit from blame", s[1], "feat: one")


@row("gitui.look", LOCAL, "gitui")
def gitui(r):
    p, ids = dirty(r)
    s = r.tui([f"{BIN}/gitui"], p, ["2", "\r"], "gitui")
    screen_ok(r, "status", s[0], "MARK")
    screen_ok(r, "history", s[1], "fix: three", "feat: one")


@row("jj.open", LOCAL, "jj")
def jj_open(r):
    p, ids = dirty(r)
    j = ["jj", "--no-pager", "--color", "never", "--config", "user.name=t", "--config", "user.email=t@example.test"]
    r.step([*j, "git", "init", "--colocate"], cwd=p)
    _, o = r.step([*j, "log", "-r", "::", "-T", 'commit_id ++ " " ++ description.first_line() ++ "\\n"'], cwd=p)
    r.check("history", ids["three"] in o and "feat: one" in o, o)
    _, o = r.step([*j, "diff", "--git"], cwd=p)
    r.check("diff", "+changed" in o, o)
    r.step([*j, "commit", "-m", "by jj"], cwd=p)
    r.check("git accepts jj's commit", r.g(p, "log", "-1", "--format=%s") == "by jj" and r.g(p, "fsck", "--no-progress", must=False) is not None and r.steps[-1]["exit"] == 0)


@row("jj.clone", FETCH, "jj")
def jj_clone(r):
    ids = r.serve()
    r.step(["jj", "git", "clone", URL, f"{r.w}/c"])
    r.check("clone", read(f"{r.w}/c/MARK") == "three\n")


@row("gh.default-repo", LOCAL, "gh")
def gh(r):
    """`gh browse` and most other commands ask api.github.com first, so without a network only this one can be controlled."""
    p, ids = dirty(r)
    r.g(p, "remote", "add", "origin", "https://github.com/acme/dep.git")
    r.g(p, "config", "remote.origin.gh-resolved", "base")
    _, o = r.step(["gh", "repo", "set-default", "--view"], cwd=p, GH_TOKEN="x", GH_NO_UPDATE_NOTIFIER="1")
    r.check("gh finds the repository from the remote", o.strip() == "acme/dep", o)


@row("delta.diff", LOCAL, "delta")
def delta(r):
    p, ids = dirty(r)
    d = [f"{BIN}/delta", "--no-gitconfig", "--paging=never", "--width=100"]
    o = r.step(d, cwd=p, inp=r.g(p, "diff") + "\n")[1]
    r.check("diff", "changed" in o and "three" in o, o)
    o = r.step(d, cwd=p, inp=r.g(p, "log", "-p") + "\n")[1]
    r.check("log -p shows full ids", all(ids[k] in o for k in ("one", "two", "three")), o)
    # blame is only formatted when git itself starts delta as its pager, so this part needs a terminal
    for flag in ([], ["-l"]):
        s = r.tui(["git", "blame", *flag, "dep.go"], p, [], "delta", GIT_PAGER=f"{BIN}/delta --no-gitconfig --paging=never")
        r.check("blame " + " ".join(flag) + " is formatted", "│" in s[0] and "package dep" in s[0], s[0])


@row("delta.submodule", ["sha1", "sha256"], "delta")
def delta_sub(r):
    """A submodule moved to another commit, short format (delta issue 2476)."""
    r.fixture(f"{r.w}/dep")
    dep = dict(r.ids)
    p, ids = dirty(r)
    r.g(p, "submodule", "--quiet", "add", f"{r.w}/dep", "sub")
    r.commit(p, "sub", 5)
    r.g(f"{p}/sub", "checkout", "-q", "v1.0.0")
    d = [f"{BIN}/delta", "--no-gitconfig", "--paging=never", "--width=200"]
    o = r.step(d, cwd=p, inp=r.g(p, "diff", "--submodule=short") + "\n")[1]
    r.check("old and new commit are shown", dep["three"][:12] in o and dep["two"][:12] in o, o)
    r.check("in delta's short form", "Subproject commit" not in o, o)


@row("git-lfs.roundtrip", LOCAL + ["g3bare"], "Git LFS")
def lfs(r):
    p, ids = dirty(r)
    r.step(["git", "lfs", "install"], cwd=p)
    r.step(["git", "lfs", "track", "*.bin"], cwd=p)
    write(f"{p}/a.bin", "large " * 1000)
    h = r.commit(p, "lfs", 5)
    r.check("a pointer is committed", "version https://git-lfs" in r.g(p, "cat-file", "-p", f"{h}:a.bin"))
    b = f"{r.w}/remote.git"
    r.step(["git", "init", "-q", "--bare", f"--object-format={r.fmt}", b], git="2.98")
    r.g(p, "push", "-q", f"file://{b}", "main", git=r.user_git)
    r.step(["git", "clone", "-q", f"file://{b}", f"{r.w}/c"])
    r.check("clone has the content", read(f"{r.w}/c/a.bin") == "large " * 1000)
    _, o = r.step(["git", "lfs", "ls-files", "-l"], cwd=f"{r.w}/c")
    r.check("ls-files", "a.bin" in o, o)
    r.step(["git", "lfs", "migrate", "import", "--yes", "--include=MARK", "--everything"], cwd=f"{r.w}/c")
    r.check("migrate import rewrites history", "version https://git-lfs" in r.g(f"{r.w}/c", "cat-file", "-p", "HEAD~2:MARK"))
    r.g(f"{r.w}/c", "fsck", "--no-progress")


@row("git-filter-repo.path", LOCAL, "git-filter-repo")
def filter_repo(r):
    p = f"{r.w}/src"
    r.fixture(p)
    r.step([PY, f"{R}/pyenv/main/bin/git-filter-repo", "--force", "--path", "MARK"], cwd=p)
    r.check("only MARK is left in three commits", r.g(p, "ls-tree", "-r", "--name-only", "HEAD") == "MARK" and r.g(p, "rev-list", "--count", "main") == "3")


@row("gitleaks.scan", LOCAL, "gitleaks")
def gitleaks(r):
    p = f"{r.w}/src"
    r.fixture(p)
    write(f"{p}/conf.py", 'key = "' + "AKI" + "A" + "Q3EGR7WZ2MXKV5TJ" + '"\n')  # made up, split so that no scanner trips over this file
    h = r.commit(p, "oops", 5)
    c = ["gitleaks", "git", "--no-banner", "--report-format", "json", "--report-path", f"{r.w}/rep.json", "."]
    r.step([*c, "--exit-code", "0"], cwd=p)
    rep = json.loads(read(f"{r.w}/rep.json"))
    r.check("found, with the full commit id", [x["Commit"] for x in rep] == [h], [x["Commit"] for x in rep])
    write(f"{p}/.gitleaksignore", rep[0]["Fingerprint"] + "\n" if rep else "")
    code, o = r.step(c, cwd=p, must=False)
    r.check("ignore by fingerprint", code == 0, o)
    os.remove(f"{p}/.gitleaksignore")
    write(f"{p}/conf.py", 'key = "' + "AKI" + "A" + "Z6YHN4PLC3DUS7BF" + '"\n')
    r.g(p, "add", "conf.py")
    code, o = r.step(["gitleaks", "git", "--no-banner", "--staged", "."], cwd=p, must=False)
    r.check("staged secret is found", code == 1, o)


@row("semantic-release.dry", LOCAL, "semantic-release")
def semrel(r):
    p = f"{r.w}/src"
    ids = r.fixture(p)
    r.step(["git", "clone", "-q", "--bare", p, f"{r.w}/remote.git"], git="2.98")
    r.g(p, "remote", "add", "origin", f"file://{r.w}/remote.git")
    r.g(p, "fetch", "-q", "origin")
    r.g(p, "branch", "-q", "-u", "origin/main")
    write(f"{p}/.releaserc.json", json.dumps({"branches": ["main"], "repositoryUrl": f"file://{r.w}/remote.git", "plugins": ["@semantic-release/commit-analyzer", "@semantic-release/release-notes-generator"]}))
    _, o = r.step([NODE, f"{R}/semrel/node_modules/semantic-release/bin/semantic-release.js", "--dry-run", "--no-ci"], cwd=p)
    r.check("next version", "The next release version is 1.0.1" in o, o[-400:])
    m = re.search(r"three \(?\[?([0-9a-f]{7,64})", o)
    r.check("notes name the commit", m and ids["three"].startswith(m.group(1)), o[-400:])


@row("starship.prompt", LOCAL, "starship")
def starship(r):
    p, ids = dirty(r)
    write(f"{r.w}/s.toml", 'format = "$git_branch|$git_commit|$git_status"\nadd_newline = false\n[git_commit]\nonly_detached = false\ntag_disabled = false\n')
    _, o = r.step(["starship", "prompt"], cwd=p, STARSHIP_CONFIG=f"{r.w}/s.toml", STARSHIP_SHELL="sh")
    r.check("branch", "main" in o, o)
    r.check("commit", ids["three"][:7] in o, o)
    r.check("changed file", "!" in o, o)
    _, o = r.step(["starship", "prompt"], cwd=p, STARSHIP_SHELL="sh")
    r.check("default configuration shows the branch", "main" in o, o)
    r.g(p, "checkout", "-q", "-f", ids["one"])
    _, o = r.step(["starship", "prompt"], cwd=p, STARSHIP_SHELL="sh")
    r.check("default configuration, detached head: shows the commit", ids["one"][:7] in o, o)


@row("oh-my-posh.prompt", LOCAL, "oh-my-posh")
def omp(r):
    p, ids = dirty(r)
    write(f"{r.w}/o.json", json.dumps({"version": 4, "blocks": [{"type": "prompt", "alignment": "left", "segments": [{"type": "git", "style": "plain", "options": {"fetch_status": True}, "properties": {"fetch_status": True}, "template": "{{ .HEAD }}|{{ .Working.String }}|{{ .Commit.Sha }}"}]}]}))
    c = [f"{BIN}/oh-my-posh", "print", "primary", "--config", f"{r.w}/o.json", "--shell", "sh"]
    _, o = r.step(c, cwd=p)
    r.check("branch", "main" in o, o)
    r.check("changed file", "~1" in o, o)
    r.check("commit", ids["three"] in o, o)
    r.g(p, "checkout", "-q", "-f", ids["one"])
    _, o = r.step(c, cwd=p)
    r.check("detached head", ids["one"][:7] in o, o)


@row("gix.look", LOCAL, "gitoxide")
def gix(r):
    p, ids = dirty(r)
    _, o = r.step(["gix", "log"], cwd=p)
    r.check("log", ids["three"][:7] in o, o)
    _, o = r.step(["gix", "status"], cwd=p)
    r.check("status", "MARK" in o, o)


@row("gix.clone", FETCH, "gitoxide")
def gix_clone(r):
    ids = r.serve()
    r.step(["gix", "clone", URL, f"{r.w}/c"])
    r.check("clone", read(f"{r.w}/c/MARK") == "three\n")
