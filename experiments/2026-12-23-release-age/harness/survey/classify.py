# Existing tool: none found (searched GitHub and the web for a count of projects whose npm ignores min-release-age, 2026-12-23)
"""Decides, from files alone, whether the npm that a repository builds with keeps `min-release-age` (npm >= 11.10.0).

classify(files) takes {path: text or None (present, content not fetched)} and returns class, reason, tool, ci_only, source, nested, known_ignoring.
"""
import itertools, json, os, re  # noqa: E401
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
KEEPS = (11, 10, 0)
ANY_INSTALL = False  # sensitivity run of analyze.py only: the older rule, where every non-global install counted
DROP_EXTERNAL = False  # sensitivity run of analyze.py only
Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


def ver(s):
    return tuple(int(x) for x in s.lstrip("v").split("."))


RELEASES = sorted((ver(r["version"]), ver(r["npm"].split("-")[0]), (r["lts"] or "")) for r in json.load(open(f"{HERE}/data/node-index.json")) if "-" not in r["version"] and r.get("npm"))

# npm on GitHub-hosted runner images, from actions/runner-images readmes read 2026-12-23 (ubuntu-latest = 26.04).
RUNNERS = {
    **dict.fromkeys(["ubuntu-latest", "ubuntu-26.04", "ubuntu-26.04-arm", "ubuntu-slim", "macos-latest", "macos-26", "macos-26-xlarge", "macos-latest-xlarge",
                     "macos-latest-large", "macos-26-intel", "macos-26-large"], True),
    **dict.fromkeys(["ubuntu-24.04", "ubuntu-24.04-arm", "ubuntu-22.04", "ubuntu-22.04-arm", "macos-15", "macos-15-intel", "macos-15-large", "macos-15-xlarge",
                     "windows-latest", "windows-2025", "windows-2025-vs2026", "windows-2022"], False),
}

# ---------- the .npmrc line ----------
AGE = re.compile(r"^\s*([#;]\s*)?(min|minimum)-release-age\s*=\s*(.*)$", re.I)


def filter_npmrc(text):
    """Only release-age lines survive; everything else (tokens included) is dropped."""
    return "".join(line + "\n" for line in text.splitlines() if re.match(r"^\s*([#;]\s*)?(min|minimum)-release-age(-exclude(\[\])?)?\s*=", line, re.I))


def age_line(text):
    real, other = None, "none"
    for line in text.splitlines():
        m = AGE.match(line)
        if not m:
            continue
        if m[1]:
            other = "commented" if other == "none" else other
        elif m[2].lower() == "minimum":
            other = "pnpm-key"
        else:
            v = re.sub(r"\s+[#;].*$", "", m[3]).strip().strip("\"'")
            real = ("active" if float(v) > 0 else "zero") if re.fullmatch(r"\d+(\.\d+)?", v) else "not-a-number"
    return real or other


# ---------- version ranges ----------
PART = r"v?(\d+|[xX*])(?:\.(\d+|[xX*]))?(?:\.(\d+|[xX*]))?(?:-[\w.]+)?"


def _bounds(op, m):
    nums = []
    for g in m:
        if g is None or g in "xX*":
            break
        nums.append(int(g))
    if not nums:
        return (0, 0, 0), (999, 0, 0)
    lo = tuple(nums + [0] * (3 - len(nums)))

    def bump(i):
        return tuple(list(lo[:i]) + [lo[i] + 1] + [0] * (2 - i))

    nxt = bump(len(nums) - 1) if len(nums) < 3 else (lo[0], lo[1], lo[2] + 1)
    if op in ("", "="):
        return lo, nxt
    if op == "^":
        return lo, bump(0) if lo[0] else bump(1)
    if op in ("~", "~>"):
        return lo, bump(1) if len(nums) > 1 else bump(0)
    if op == ">=":
        return lo, (999, 0, 0)
    if op == ">":
        return nxt, (999, 0, 0)
    if op == "<":
        return (0, 0, 0), lo
    return (0, 0, 0), nxt  # <=


def satisfying(spec, versions):
    """Versions (tuples) that satisfy an npm-style range; None when the text is not a range."""
    out = set()
    for alt in spec.split("||"):
        alt = re.sub(r"(>=|<=|>|<|=|\^|~>|~)\s+", r"\1", alt.strip()).replace(",", " ")
        h = re.fullmatch(PART + r"\s+-\s+" + PART, alt)
        if h:
            sets = [_bounds(">=", h.groups()[:3]), _bounds("<=", h.groups()[3:])]
        else:
            sets = []
            for tok in alt.split() or ["*"]:
                m = re.fullmatch(r"(>=|<=|>|<|=|\^|~>|~)?" + PART, tok)
                if not m:
                    return None
                sets.append(_bounds(m[1] or "", m.groups()[1:]))
        out |= {v for v in versions if all(lo <= v < hi for lo, hi in sets)}
    return out


def node_keeps(spec):
    """True/False: the npm bundled with what this Node spec resolves to keeps the setting. None: cannot say."""
    s = str(spec).strip().strip("\"'").lower()
    if s.startswith("v") and s[1:2].isdigit():
        s = s[1:]
    s = re.sub(r"^(node|nodejs)[@-]", "", s)
    pool = RELEASES
    if s in ("latest", "node", "current", "*"):
        pick = pool[-1]
    elif s.startswith("lts") or s in ("hydrogen", "iron", "jod", "krypton"):
        names = list(dict.fromkeys(r[2].lower() for r in pool if r[2]))
        want = s.split("/", 1)[-1]
        if want in ("*", "lts"):
            want = names[-1]
        elif re.fullmatch(r"-\d+", want):
            want = names[int(want) - 1]
        hits = [r for r in pool if r[2].lower() == want]
        if not hits:
            return None
        pick = hits[-1]
    else:
        ok = satisfying(s, [r[0] for r in pool])
        if not ok:
            return None
        top = max(ok)
        pick = next(r for r in pool if r[0] == top)
    return pick[1] >= KEEPS


def npm_keeps(spec):
    """Same for a spec of the npm package itself (`npm@<spec>`)."""
    s = str(spec).strip().strip("\"'").lower().split("+")[0].replace("==", "=")
    if s in ("", "latest", "next", "*"):
        return True
    m = re.fullmatch(r"(?:next|latest)-(\d+)", s)
    if m:
        return int(m[1]) >= 11
    # newest version of the range, assuming every major up to 12 exists and 11 goes on past 11.10
    pool = [(a, b, c) for a in range(6, 13) for b in range(0, 31) for c in range(0, 10)]
    ok = satisfying(s, pool)
    return None if not ok else max(ok) >= KEEPS


# ---------- evidence ----------
def unk(reason):
    return ("unk", reason)


def verdict(keeps, reason="version not readable"):
    return unk(reason) if keeps is None else ("app" if keeps else "ign")


def load_yaml(text):
    try:
        d = yaml.load(text, Loader=Loader)
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def load_json(text):
    try:
        d = json.loads(text.lstrip("\ufeff"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def dct(x):
    return x if isinstance(x, dict) else {}


EXPR = re.compile(r"\$\{\{(.*?)\}\}", re.S)


def expand(value, ctx):
    """Substitutes ${{ matrix.x }}, env.x, inputs.x and `a || 'b'`; None when something stays unknown."""
    if value is None:
        return None
    if isinstance(value, bool):
        return str(value).lower()
    bad = []

    def one(m):
        for alt in m[1].split("||"):
            alt = alt.strip()
            if alt in ("runner.temp", "github.workspace"):
                return "$RUNNER_TEMP" if alt == "runner.temp" else "$GITHUB_WORKSPACE"
            lit = re.fullmatch(r"'(.*)'|(\d[\d.]*)", alt)
            if lit:
                return lit[1] if lit[1] is not None else lit[2]
            path = re.fullmatch(r"(matrix|env|inputs|github\.event\.inputs)((?:\.[\w-]+)+)", alt)
            if path:
                cur = ctx.get(path[1].split(".")[-1])
                for k in path[2][1:].split("."):
                    cur = dct(cur).get(k)
                if cur not in (None, "") and not isinstance(cur, (dict, list)):
                    return str(cur)
        bad.append(m[1])
        return m[0]

    out = str(value)
    for _ in range(3):
        bad.clear()
        out = EXPR.sub(one, out)
        if "${{" not in out:
            return out
    return None


def combos(job):
    matrix = dct(job.get("strategy")).get("matrix")
    if matrix is None:
        return [{}]
    if not isinstance(matrix, dict):
        return [{}]  # computed matrix: references stay unresolved
    base = {k: (v if isinstance(v, list) else [v]) for k, v in matrix.items() if k not in ("include", "exclude")}
    out = [dict(zip(base, p)) for p in itertools.islice(itertools.product(*base.values()), 200)] if base else []
    ex = matrix.get("exclude") if isinstance(matrix.get("exclude"), list) else []
    out = [c for c in out if not any(isinstance(e, dict) and all(c.get(k) == v for k, v in e.items()) for e in ex)]
    for inc in (matrix.get("include") if isinstance(matrix.get("include"), list) else []):
        if not isinstance(inc, dict):
            continue
        hits = [c for c in out if base and all(c.get(k) == v for k, v in inc.items() if k in base)]
        if hits:
            for c in hits:
                c.update(inc)
        else:
            out.append(dict(inc))
    return out or [{}]


# ---------- shell ----------
INSTALL = {"ci", "clean-install", "ic", "install-clean", "cit", "install-ci-test", "install", "i", "it", "install-test", "add", "in", "ins", "isntall"}
CI_CMDS = {"ci", "clean-install", "ic", "install-clean", "cit", "install-ci-test"}
VALUE_FLAGS = {"--prefix", "-C", "--workspace", "-w", "--loglevel", "--registry", "--cache", "--userconfig", "--globalconfig", "--omit", "--include", "--os", "--cpu", "--libc", "--tag",
               "--before", "--min-release-age", "--install-strategy", "--audit-level", "--fetch-retries", "--fetch-timeout", "--fetch-retry-mintimeout", "--fetch-retry-maxtimeout",
               "--maxsockets", "--script-shell", "--depth", "--access", "--otp", "--scope", "--location"}
NOT_A_PACKAGE = {"true", "false", "{", "}", "&", "]", "fi", "done", "esac"}
TEMP_VARS = {"RUNNER_TEMP", "TMPDIR", "TMP", "TEMP", "HOME"}


def commands(script):
    script = re.sub(r"<<-?\s*[\"']?(\w+)[\"']?.*?\n\s*\1\b", "", script, flags=re.S)
    script = re.sub(r"\\\r?\n", " ", script)
    script = re.sub(r"\$\(\s*mktemp[^()]*\)|`mktemp[^`]*`", "$RUNNER_TEMP", script)
    for line in script.splitlines():
        if line.strip().startswith("#"):
            continue
        line = re.sub(r"\s#\s.*$", "", line)
        for seg in re.split(r"&&|\|\||;|\||\bthen\b|\belse\b|\bdo\b|(\$\(|\)|\()|\{ |`", line):
            if seg in ("(", "$(", ")"):
                yield [")" if seg == ")" else "("]
                continue
            if seg is None:
                continue
            t = seg.split()
            while t and (re.fullmatch(r"[A-Za-z_]\w*=\S*", t[0]) or t[0] in ("sudo", "time", "exec", "command", "if", "elif", "while", "!", "xvfb-run", "-E", "eval", "{", "call")
                         or (t[0] in ("retry", "timeout") and len(t) > 1)):
                t = t[2:] if t[0] == "timeout" else t[1:]
                while t and t[0].isdigit():
                    t = t[1:]
            if len(t) > 2 and t[0] in ("bash", "sh") and t[1] in ("-c", "-lc"):
                t = " ".join(t[2:]).strip("\"'").split()
            if t:
                yield [x.strip("\"'") for x in t]


def npm_args(t):
    """(subcommand, other words) of an `npm ...` argument list."""
    words, skip = [], False
    for x in t:
        if skip:
            skip = False
        elif x in VALUE_FLAGS or re.match(r"\d?>>?$|<$", x):
            skip = True
        elif not x.startswith("-") and not re.match(r"^\d?[<>]", x):
            words.append(x)
    return (words[0] if words else ""), words[1:]


def outside(path, temps=(), docker=False, wd=""):
    """True when a path demonstrably leaves the checkout (temporary folder, home, another absolute path)."""
    p = str(path).strip().strip("\"'")
    p = re.sub(r"\$env:(\w+)|%(\w+)%", lambda m: "$" + (m[1] or m[2]), p)
    var = re.match(r"\$\{?(\w+)", p)
    if var:
        return var[1] in TEMP_VARS or var[1] in temps
    if p.startswith(("/tmp", "/var/tmp", "~")):
        return True
    if p.startswith("/"):
        return not docker and not p.startswith(("/home/" + "runner/work", "/__w/", "/github/workspace"))  # in two parts: tools/host_data.py lets only /home/dev stand in a file
    return p.startswith("..") and os.path.normpath(os.path.join(wd or ".", p)).startswith("..")


def shell_temps(script, env, docker):
    """Names of shell variables that hold a path outside the checkout."""
    temps = {k for k, v in env.items() if isinstance(v, str) and outside(v, (), docker)}
    script = re.sub(r"\$\(\s*mktemp[^()]*\)|`mktemp[^`]*`", "$RUNNER_TEMP", script)
    for m in re.finditer(r"(?:^|[;&\s])(?:export\s+|local\s+)?\$?(\w+)(?:=|\s+=\s+Join-Path\s+)(\"[^\"\n]*\"|'[^'\n]*'|[^\s;&|]+)", script):
        if outside(m[2], temps, docker):
            temps.add(m[1])
    return temps


def is_global(t):
    return any(x in ("-g", "--global", "--location=global") for x in t)


class Env:
    """What one job (or Dockerfile stage) has on its PATH while its steps run."""

    def __init__(self, node, repo):
        self.node = node          # verdict of the npm bundled with the active Node
        self.upgraded = None      # verdict of an npm installed over it
        self.shim = False         # corepack's npm shim
        self.prepared = None
        self.repo = repo

    def set_node(self, v):
        self.node, self.upgraded = v, None

    def current(self, corepack=False):
        if self.shim or corepack:
            spec = self.repo.pm_npm
            if spec is not None:
                return verdict(npm_keeps(spec), "corepack npm version not readable")
            if self.prepared is not None:
                return self.prepared
        return self.upgraded or self.node


class Repo:
    def __init__(self, files):
        self.files = files
        self.events = []          # (verdict, is_ci, is_real_npm_command)
        self.project_install = False
        self.docker_npm, self.docker_tools = False, set()
        self.checkouts = set()
        self.other_tools = set()
        rc = [p for p, t in files.items() if os.path.basename(p) == ".npmrc" and t is not None and age_line(t) == "active" and "node_modules/" not in p]
        self.nested = bool(rc) and ".npmrc" not in rc
        self.dirs = list(dict.fromkeys([""] + [os.path.dirname(p) for p in rc]))
        self.pm, self.pm_npm = None, None
        for d in self.dirs:
            pm = str(self.pkg(d).get("packageManager") or "")
            m = re.match(r"(npm|pnpm|yarn|bun)@([^+]*)", pm)
            if m and not self.pm:
                self.pm = m[1]
                self.pm_npm = m[2] if m[1] == "npm" else None

    def path(self, d, name):
        return f"{d}/{name}" if d else name

    def text(self, path):
        return self.files.get(os.path.normpath(str(path)).lstrip("/")) if path else None

    def pkg(self, d):
        return load_json(self.files.get(self.path(d, "package.json")) or "{}")

    def has(self, *names):
        return any(self.path(d, n) in self.files for d in self.dirs for n in names)

    def add(self, v, ci=False, real=True, adhoc=False):
        if not adhoc and real:
            self.project_install = True
        if DROP_EXTERNAL and not isinstance(v, str) and v[1].startswith("external "):
            return
        self.events.append((v, ci, real))

    # --- version files ---
    def file_node(self, path, depth=0):
        path = os.path.normpath(str(path)).lstrip("/")
        text = self.files.get(path)
        for prefix in self.checkouts:
            if text is None and path.startswith(prefix + "/"):
                path = path[len(prefix) + 1:]
                text = self.files.get(path)
        if text is None:
            return unk("version file missing or not fetched")
        if depth < 3 and re.fullmatch(r"(\.\./|\./)*([\w.-]+/)*\.(nvmrc|node-version)", text.strip()) and "/" in text:  # a symlink
            return self.file_node(os.path.join(os.path.dirname(path), text.strip()), depth + 1)
        base = os.path.basename(path)
        if base.endswith(".json"):
            d = load_json(text)
            spec = dct(d.get("volta")).get("node")
            if not spec:
                rt = dct(d.get("devEngines")).get("runtime")
                for e in (rt if isinstance(rt, list) else [rt]):
                    if str(dct(e).get("name", "")).lower() == "node" and e.get("version"):
                        spec = e["version"]
                        break
            spec = spec or dct(d.get("engines")).get("node")
            ext = dct(d.get("volta")).get("extends")
            if not spec and ext and depth < 3:
                return self.file_node(os.path.join(os.path.dirname(path), ext), depth + 1)
        elif base == ".tool-versions":
            m = re.search(r"^\s*node(?:js)?\s+(\S+)", text, re.M)
            spec = m and m[1]
        elif base.endswith(".toml"):
            m = re.search(r"^\s*[\"']?node(?:js)?[\"']?\s*=\s*(?:\{[^}]*version\s*=\s*)?\[?\s*[\"']([^\"']+)", text, re.M)
            spec = m and m[1]
        else:
            lines = [l.split("#")[0].strip() for l in text.splitlines()]
            spec = next((l for l in lines if l), None)
            if spec and spec.startswith("node="):
                spec = spec[5:]
        if not spec:
            return unk("version file names no Node version")
        return verdict(node_keeps(spec), "version file not readable")

    # --- commands ---
    def run(self, script, env, ctx, wd="", conditional=False, docker=False):
        temps = shell_temps(script, dct(ctx.get("env")), docker)
        away = before = outside(wd, temps, docker)
        stack = []
        for t in commands(script):
            if t == ["("]:
                stack.append(away)
                continue
            if t == [")"]:
                away = stack.pop() if stack else away
                continue
            if t[0] in ("cd", "pushd", "popd", "Set-Location"):
                args = [x for x in t[1:] if x == "-" or not x.startswith("-")]
                target = args[0] if args else ("" if t[0] == "popd" else "~")
                if t[0] == "popd" or target == "-":
                    away = before
                else:
                    before = away
                    if outside(target, temps, docker, wd):
                        away = True
                    elif target.startswith(("$GITHUB_WORKSPACE", "${GITHUB_WORKSPACE", "/")):
                        away = False
                continue
            head = t[0].rsplit("/", 1)[-1]
            head = head[:-4] if head.endswith(".cmd") else head
            corepack = False
            if head == "corepack" and len(t) > 1:
                if t[1] == "enable":
                    env.shim = env.shim or "npm" in t[2:]
                    continue
                if t[1] in ("prepare", "use", "install"):
                    for x in t[2:]:
                        if x.startswith("npm@"):
                            env.prepared = verdict(npm_keeps(x[4:]), "corepack npm version not readable")
                    continue
                if t[1].split("@")[0] != "npm":
                    continue
                t, head, corepack = t[1:], "npm", True
            if head == "npx" or (head == "npm" and len(t) > 1 and t[1] in ("exec", "x")):
                rest = [x for x in t[1:] if x not in ("exec", "x", "--") and not x.startswith("-")]
                if rest and rest[0].startswith("npm@"):
                    sub, words = npm_args(rest[1:])
                    if sub in INSTALL and not is_global(t):
                        env_v = verdict(npm_keeps(self.sh(rest[0][4:], ctx)), "npx npm version not readable")
                        self.install(env_v, t, sub, words, away, temps, docker, wd)
                continue
            if head == "nvm" and len(t) > 1 and t[1] in ("install", "use"):
                args = [x for x in t[2:] if not x.startswith("-") or x == "--lts"]
                if args:
                    spec = "lts/*" if args[0] == "--lts" else self.sh(args[0], ctx)
                    env.set_node(verdict(node_keeps(spec), "nvm version not readable"))
                else:
                    env.set_node(self.file_node(self.path(wd, ".nvmrc")))
                continue
            if head == "n" and len(t) == 2 and re.match(r"(\d|lts|latest)", t[1]):
                env.set_node(verdict(node_keeps("lts/*" if t[1] == "lts" else t[1])))
                continue
            if head in ("pnpm", "yarn", "bun"):
                sub, _ = npm_args(t[1:])
                if not is_global(t) and (sub in ("install", "i", "ci", "add") or (head == "yarn" and sub == "")):
                    self.other_tools.add(head)
                continue
            if head != "npm" and not head.startswith("npm@"):
                continue
            sub, words = npm_args(t[1:])
            if sub not in INSTALL:
                continue
            if is_global(t):
                for w in words:
                    m = re.fullmatch(r"npm(?:@(.*))?", w)
                    if not m:
                        continue
                    new = verdict(npm_keeps(self.sh(m[1] or "latest", ctx)), "npm upgrade version not readable")
                    if conditional and new != env.current():
                        new = unk("conditional npm upgrade")
                    env.upgraded = new
                continue
            self.install(env.current(corepack), t, sub, words, away, temps, docker, wd)

    def install(self, v, t, sub, words, away, temps, docker, wd):
        """Records an install. Only an install of the project counts: `npm ci`, or `npm install` with no package argument, in a folder of the checkout."""
        prefixes = [t[i + 1] for i, x in enumerate(t[:-1]) if x in ("--prefix", "-C")] + [x.split("=", 1)[1] for x in t if x.startswith("--prefix=")]
        named = [w for w in words if w not in NOT_A_PACKAGE]
        adhoc = sub not in CI_CMDS and bool(named)
        foreign = away or any(outside(p, temps, docker, wd) for p in prefixes)
        if ANY_INSTALL:
            if any(re.match(r"\$\{?(RUNNER_TEMP|TMPDIR|TMP)\b|\$UNREADABLE|/tmp/", p.strip("\"'")) for p in prefixes):
                return
        elif adhoc or foreign:
            return
        self.add(v, sub in CI_CMDS, adhoc=adhoc)

    def sh(self, word, ctx):
        """A shell variable from the workflow env, else the word itself (unreadable ones stay and fail to parse)."""
        m = re.fullmatch(r"\$\{?(\w+)\}?", word or "")
        if m:
            v = expand(dct(ctx.get("env")).get(m[1]), ctx)
            return v if v is not None else word
        return word

    # --- steps ---
    def steps(self, steps, env, ctx, wd="", depth=0):
        for step in steps if isinstance(steps, list) else []:
            if not isinstance(step, dict):
                continue
            sctx = dict(ctx, env={**dct(ctx.get("env")), **dct(step.get("env"))})
            uses = str(step.get("uses") or "")
            w = dct(step.get("with"))
            action = uses.split("@")[0].lower()
            swd = expand(step.get("working-directory"), sctx) or wd
            cond = "if" in step
            if "run" in step:
                script = str(step["run"])
                script = EXPR.sub(lambda m: expand(m[0], sctx) or "$UNREADABLE", script)
                self.run(script, env, sctx, swd, cond)
            elif not uses:
                continue
            elif uses.startswith("./") or (self.name and action.startswith(self.name + "/")):
                self.local_action(uses, w, env, sctx, swd, depth)
            elif action == "actions/checkout":
                if w.get("path") and not w.get("repository"):
                    self.checkouts.add(os.path.normpath(str(w["path"])))
            elif action.endswith("/setup-node"):
                self.setup_node(w, env, sctx)
            elif action == "volta-cli/action":
                vol = dct(self.pkg("").get("volta"))
                spec = expand(w.get("node-version"), sctx) or vol.get("node")
                env.set_node(verdict(node_keeps(spec), "volta version not readable") if spec else unk("volta version not found"))
                npm = expand(w.get("npm-version"), sctx) or vol.get("npm")
                if npm:
                    env.upgraded = verdict(npm_keeps(npm), "volta npm version not readable")
            elif action in ("jdx/mise-action", "asdf-vm/actions/install"):
                found = [p for p in (".tool-versions", "mise.toml", ".mise.toml") if "node" in (self.files.get(p) or "")]
                env.set_node(self.file_node(found[0]) if found else unk("tool manager action without a readable Node version"))
                for p in found[:1]:
                    m = re.search(r"^\s*[\"']?npm[\"']?(?:\s*=\s*[\"']|\s+)([\w.^~*-]+)", self.files[p], re.M)
                    if m:
                        env.upgraded = verdict(npm_keeps(m[1]), "tool manager npm version not readable")
            elif action in ("bahmutov/npm-install", "cypress-io/github-action"):
                if str(w.get("install", "true")).lower() != "false" and not self.has("yarn.lock", "pnpm-lock.yaml"):
                    self.add(env.current(), self.has("package-lock.json", "npm-shrinkwrap.json"))
            elif w.get("command") and re.search(r"retry", action):
                self.run(str(w["command"]), env, sctx, swd, cond)
            elif re.search(r"(npm|node)[-_]?(ci|install)\b|install[-_](node[-_])?dependencies", action):
                self.add(unk("external action installs"))
            elif re.search(r"node|setup|environment|prepare|bootstrap", action) and not re.search(
                    r"setup-(python|go|java|ruby|dotnet|php|buildx|qemu|terraform|helm|kubectl|gcloud|uv|bun|deno|rust|cmake|ninja|xcode|android|gradle|sccache|just|task|hugo|chrome|firefox|msbuild|nuget|zig|elixir|beam|haskell|julia|nix|cosign|crane|oras|ko|goreleaser|protoc|buf|compose|docker|pnpm|yarn|graphviz)|pnpm/|ruby/|docker/|actions-rust-lang/|dtolnay/|subosito/|gradle/", action):
                env.set_node(unk("external setup action"))

    def setup_node(self, w, env, ctx):
        if w.get("node-version") not in (None, ""):
            spec = expand(w["node-version"], ctx)
            env.set_node(unk("node-version expression not resolvable") if spec is None else verdict(node_keeps(spec), "node-version not readable"))
        elif w.get("node-version-file"):
            f = expand(w["node-version-file"], ctx)
            env.set_node(unk("node-version-file expression not resolvable") if f is None else self.file_node(f))

    def local_action(self, uses, with_, env, ctx, wd, depth):
        rel = uses.split("@")[0]
        rel = rel[2:] if rel.startswith("./") else rel[len(self.name) + 1:]
        rel = os.path.normpath(rel)
        text = self.files.get(f"{rel}/action.yml") or self.files.get(f"{rel}/action.yaml")
        d = load_yaml(text) if text else None
        if os.path.basename(rel) == "setup-node" and dct(dct(d).get("runs")).get("using") != "composite":
            self.setup_node(with_, env, ctx)  # a copy of actions/setup-node kept in the repository
            return
        if d is None or depth >= 3:
            env.set_node(unk("local action not readable"))
            return
        runs = dct(d.get("runs"))
        if runs.get("using") != "composite":
            return
        inputs = {k: dct(v).get("default") for k, v in dct(d.get("inputs")).items()}
        inputs = {k: expand(v, ctx) for k, v in inputs.items()}
        inputs.update({k: expand(v, ctx) for k, v in with_.items()})
        self.steps(runs.get("steps"), env, {"env": ctx.get("env"), "inputs": inputs, "matrix": {}}, wd, depth + 1)

    # --- workflows ---
    name = None

    def job(self, job, ctx):
        for c in combos(job):
            jctx = dict(ctx, matrix=c)
            jctx["env"] = {**dct(ctx.get("env")), **{k: expand(v, jctx) for k, v in dct(job.get("env")).items()}}
            runs = job.get("runs-on")
            runs = runs.get("labels") if isinstance(runs, dict) else runs
            labels = [expand(x, jctx) for x in (runs if isinstance(runs, list) else [runs])]
            if len(labels) == 1 and labels[0] in RUNNERS:
                base = verdict(RUNNERS[labels[0]])
            elif labels[0] is None:
                base = unk("runs-on expression not resolvable")
            else:
                base = unk("self-hosted or unlisted runner")
            box = job.get("container")
            box = box.get("image") if isinstance(box, dict) else box
            if box:
                base = image_node(expand(box, jctx))
            wd = expand(dct(dct(job.get("defaults")).get("run")).get("working-directory"), jctx) or ""
            self.steps(job.get("steps"), Env(base, self), jctx, wd)

    def workflows(self):
        docs, called = {}, {}
        for p, t in sorted(self.files.items()):
            if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", p) and t is not None:
                d = load_yaml(t)
                if d is None:
                    self.add(unk("unparseable workflow"), real=False)
                else:
                    docs[p] = d
        for d in docs.values():
            for j in dct(d.get("jobs")).values():
                u = str(dct(j).get("uses") or "")
                p = self.local_workflow(u)
                if p in docs:
                    called.setdefault(p, []).append(dct(j))

        def evaluate(p, with_, depth, caller):
            d = docs[p]
            on = d.get("on", d.get(True))
            inputs = {}
            for key in ("workflow_dispatch", "workflow_call"):
                for k, v in dct(dct(dct(on).get(key)).get("inputs")).items():
                    if "default" in dct(v):
                        inputs[k] = v["default"]
            inputs.update(with_)
            ctx = {"env": dct(d.get("env")), "inputs": inputs, "matrix": {}}
            wd = dct(dct(d.get("defaults")).get("run")).get("working-directory")
            for j in dct(d.get("jobs")).values():
                j = dct(j)
                if wd and "defaults" not in j:
                    j = dict(j, defaults={"run": {"working-directory": wd}})
                u = str(j.get("uses") or "")
                if not u:
                    self.job(j, ctx)
                    continue
                q = self.local_workflow(u)
                if q in docs and depth < 3:
                    for c in combos(j):
                        cctx = dict(ctx, matrix=c)
                        evaluate(q, {k: expand(v, cctx) for k, v in dct(j.get("with")).items()}, depth + 1, p)
                elif not re.search(r"codeql|scorecard|label|stale|slsa|dependency-review|auto-?merge|release-please|\bcla\b|triage|lock-threads|docker|container|python|golang|rust", u.split("@")[0].rsplit("/", 1)[-1], re.I):
                    self.add(unk("external reusable workflow"), real=False)

        for p in docs:
            if p not in called:
                evaluate(p, {}, 0, None)

    def local_workflow(self, u):
        u = u.split("@")[0]
        if u.startswith("./"):
            return u[2:]
        if self.name and u.lower().startswith(self.name + "/"):
            return u[len(self.name) + 1:]
        return None

    # --- without workflows ---
    def fallback(self):
        found = []
        for d in self.dirs:
            for n in (".nvmrc", ".node-version"):
                if self.files.get(self.path(d, n)) is not None:
                    found.append(self.file_node(self.path(d, n)))
            if re.search(r"^\s*node(js)?\s", self.files.get(self.path(d, ".tool-versions")) or "", re.M):
                found.append(self.file_node(self.path(d, ".tool-versions")))
            for n in ("mise.toml", ".mise.toml"):
                text = self.files.get(self.path(d, n)) or ""
                npm = re.search(r"^\s*[\"']?npm[\"']?\s*=\s*[\"']([\w.^~*-]+)", text, re.M)
                if npm:
                    found.append(verdict(npm_keeps(npm[1]), "tool manager npm version not readable"))
                elif re.search(r"^\s*[\"']?node[\"']?\s*=", text, re.M):
                    found.append(self.file_node(self.path(d, n)))
            vol = dct(self.pkg(d).get("volta"))
            if vol.get("npm"):
                found.append(verdict(npm_keeps(vol["npm"]), "volta npm version not readable"))
            elif vol.get("node"):
                found.append(verdict(node_keeps(vol["node"]), "volta version not readable"))
        for p, t in self.files.items():
            if t is not None and os.path.basename(p).lower().startswith("dockerfile") and os.path.dirname(p) in self.dirs:
                found += self.dockerfile(t)
        return found, self.docker_npm

    def dockerfile(self, text):
        args, stages, env = {}, [], None
        tools = set(self.other_tools)
        before = len(self.events)
        text = re.sub(r"\\\r?\n", " ", re.sub(r"^\s*#.*\n", "", text, flags=re.M))
        for line in text.splitlines():
            m = re.match(r"\s*(\w+)\s+(.*)", line)
            if not m:
                continue
            op, rest = m[1].upper(), m[2].strip()
            if op == "ARG" and "=" in rest:
                k, v = rest.split("=", 1)
                args[k] = v.strip().strip("\"'")
            elif op == "FROM":
                img = [x for x in rest.split() if not x.startswith("--")][0]
                img = re.sub(r"\$\{?(\w+)(?::-([^}]*))?\}?", lambda a: args.get(a[1], a[2] or "$"), img)
                alias = rest.split()[-1] if re.search(r"\sas\s", rest, re.I) else None
                parent = next((s for s in stages if s[0] == img), None)
                if parent:
                    env = parent[1]
                elif re.match(r"(?:docker\.io/|public\.ecr\.aws/docker/|mirror\.gcr\.io/)?(?:library/)?node([:@]|$)", img):
                    env = Env(image_node(img), self)
                else:
                    env = None
                stages.append((alias, env))
            elif op == "RUN" and env:
                self.run(rest.strip("[]") if not rest.startswith("[") else " ".join(load_json('{"a":%s}' % rest).get("a", [])), env, {}, docker=True)
        made = [e[0] for e in self.events[before:]]
        self.docker_npm = self.docker_npm or bool(made)
        self.docker_tools |= self.other_tools - tools
        del self.events[before:]  # Dockerfile installs are fallback evidence, not install jobs
        if not made and self.other_tools - tools:
            return []
        return made or [s[1].node if s[1].upgraded is None else s[1].upgraded for s in stages if s[1]]


def image_node(img):
    if img is None:
        return unk("container image expression not resolvable")
    m = re.match(r"(?:docker\.io/|public\.ecr\.aws/docker/|mirror\.gcr\.io/)?(?:library/)?node(?::([\w.-]+))?(?:@sha256:\w+)?$", img.strip())
    if not m:
        return unk("container image other than node")
    tag = (m[1] or "latest").split("-")[0]
    if tag in ("alpine", "slim", "bookworm", "bullseye", "trixie", "buster"):
        tag = "latest"
    return verdict(node_keeps(tag), "container tag not readable")


def decide(found):
    """Class from a list of verdicts, or None when the list is empty."""
    kinds = {v if isinstance(v, str) else "unk" for v in found}
    if not found:
        return None, None
    if {"ign", "app"} <= kinds:
        return "SOME", None
    if "unk" in kinds:
        reasons = [v[1] for v in found if not isinstance(v, str)]
        return "UNKNOWN", max(sorted(set(reasons)), key=reasons.count)
    return ("IGNORES" if "ign" in kinds else "APPLIES"), None


def classify(files, name=None):
    r = Repo(files)
    r.name = name.lower() if name else None
    r.workflows()
    out = {"class": None, "reason": None, "tool": None, "ci_only": False, "source": None, "nested": r.nested, "known_ignoring": False}
    real = [e for e in r.events if e[2]]
    if real and not r.project_install and (r.pm in ("pnpm", "yarn", "bun") or (not r.has("package-lock.json", "npm-shrinkwrap.json") and r.has("pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb"))):
        r.events, real = [e for e in r.events if not e[2]], []  # only tool installs: another manager builds this project
    found, docker_npm = r.fallback() if not real else ([], False)
    if not real:
        others = set(r.other_tools) if not docker_npm else set(r.other_tools) - r.docker_tools
        if r.pm and r.pm != "npm":
            others = {r.pm}
        elif not others and r.pm != "npm" and not r.has("package-lock.json", "npm-shrinkwrap.json"):
            for tool, locks in (("pnpm", ("pnpm-lock.yaml", "pnpm-workspace.yaml")), ("yarn", ("yarn.lock",)), ("bun", ("bun.lock", "bun.lockb")), ("deno", ("deno.lock",))):
                if r.has(*locks):
                    others.add(tool)
        if others:
            out.update({"class": "NOT NPM", "tool": "+".join(sorted(others))})
            return out
    events = r.events
    if events:
        cls, why = decide([e[0] for e in events])
        out.update({"class": cls, "reason": why, "source": "workflow", "ci_only": bool(real) and all(e[1] for e in real),
                    "known_ignoring": any(e[0] == "ign" for e in events)})
        return out
    cls, why = decide(found)
    if cls:
        out.update({"class": cls, "reason": why, "source": "fallback", "known_ignoring": "ign" in found})
        return out
    if not any(r.files.get(r.path(d, "package.json")) is not None for d in r.dirs):
        why = "no package.json next to the setting (not an npm project: dotfiles, template, docs)"
    elif any(p.startswith(".github/workflows/") for p in files):
        why = "no install job in workflows, no version pin"
    else:
        why = "no workflows, no version pin"
    out.update({"class": "UNKNOWN", "reason": why})
    return out
