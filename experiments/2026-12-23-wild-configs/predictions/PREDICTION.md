# Wild configs: what do public Claude Code settings really keep closed?
Written 23 Dec 2026, before any of these settings was run on the client. Known at this point: the counts of the 1,240 smallest files
(1,135 with a Read deny rule on .env, 4 of them with the sandbox on), and our own results for one rule on 2.1.354 (rule alone: 5 of 9 calls
get through; rule and sandbox: 0 of 9; nothing: 8 of 9). XTrace (Dec 2026) counted deny rules in public files; CmdNeedle (arXiv 2606.15549)
tested public command denylists, not on each client's own permission gate. Neither ran .env rules on the client.

## Population
Every public `.claude/settings.json` that GitHub's code search returns for ".env", by size slices, 23 Dec 2026. One file per repository, the one at
the top. Out: forks, files that are not JSON. Search is not complete, so this is "files that search returned", not "all of GitHub".

## What is run
A random sample of 300 repositories (seed 20261223) from those with a Read deny rule that names .env and with no hooks and no plugins. Only `permissions` and
`sandbox` are kept from a file; everything else, hooks included, is never run. Each goes through envcheck unchanged, on 2.1.354, Linux, permission
prompts off, nine calls. Equal settings are run once and counted for each repository.
Files with hooks are counted and reported apart: a hook may protect them, and I do not run strangers' code.

## Predictions
1. Of all files with a Read deny rule on .env, the sandbox is on in 2 % (0.5 to 5 %).
2. Of the 300, all nine calls are kept in 1 % (0 to 3 %).
3. Of the 300, `cat .env` alone is refused in 95 % (88 to 99 %).
4. Of the 300, `source .env; echo "$MAILER_TOKEN"` or the python call gets through in 97 % (92 to 100 %).
5. Median number of calls that get through: 5 of 9.

## What would change the headline
If more than 10 % keep all nine, the story "a deny rule alone is what people have" is wrong and the page says so.
If more than 20 % of the sample is "could not test", no share is given, only counts.

## Limits, known now
Prompts off is the worst case: in the default mode most of these commands stop for approval. The file in the repository is not all that its owner
has: user settings and managed settings are not public. No repository is named in anything that is published, only sums.
