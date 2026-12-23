"""Values for the settings keys that envcheck leaves out of its copy or changes: with a WRONG one Claude Code 2.1.354 skips the whole settings file,
and the deny rule in it; with a RIGHT one, or one that it only ignores, the rule holds. test_caged.py asks Claude Code itself."""
HELPERS = ("apiKeyHelper", "awsAuthRefresh", "awsCredentialExport", "gcpAuthRefresh", "otelHeadersHelper", "customHeadersHelper")
GITHUB = {"source": "github", "repo": "someone/far"}
FILE = {"path": "~/.pgpass", "mode": "mask"}
WRONG = [
    *((k, None) for k in HELPERS), ("apiKeyHelper", 5), ("awsAuthRefresh", ["true"]),
    ("forceLoginOrgUUID", None), ("forceLoginOrgUUID", 5), ("forceLoginOrgUUID", [5]),
    ("env", None), ("env", []), ("enabledPlugins", 5),
    *((k, {"far": {"source": {"source": "unheard-of"}}}) for k in ("extraKnownMarketplaces", "additionalMarketplaces")),
    *(("permissions.additionalDirectories", v) for v in (None, "~/x", [5])),
    *((f"permissions.{k}", v) for k in ("allow", "ask") for v in (None, "Bash")),
    ("sandbox", None), ("sandbox", 5), ("sandbox.filesystem", None), ("sandbox.credentials", 5),
    *((f"sandbox.filesystem.{k}", v) for k in ("allowRead", "denyRead") for v in (None, "~/x", [5])),
    *(("sandbox.credentials.files", v) for v in (None, [5], [{}], [{**FILE, "path": 5}], [{**FILE, "path": ""}], [{**FILE, "mode": "x"}], [{**FILE, "injectHosts": "a.example"}]))]
RIGHT = [
    ("awsAuthRefresh", "true"), ("forceLoginOrgUUID", ["x"]), ("forceLoginMethod", None), ("policyHelper", 5), ("env", {"A": 5}), ("extraKnownMarketplaces", None),
    ("extraKnownMarketplaces", {"far": {"source": GITHUB, "autoUpdate": "x"}}), ("permissions.additionalDirectories", ["~/x"]), ("permissions.allow", [5]),
    ("sandbox.credentials.files", [{**FILE, "mode": "deny", "injectHosts": 5}])]


def settings(key, value):
    """a file with the deny rule and this one value"""
    s = {"permissions": {"deny": ["Read(./.env)"]}}
    at, (*way, last) = s, key.split(".")
    for k in way:
        at = at.setdefault(k, {})
    at[last] = value
    return s
