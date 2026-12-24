# Guesses, written before any install run (23 Dec 2026)
Versions: npm 12.2.3, pnpm 12.30.1, Yarn 4.19.0, Bun 1.5.0 on Node 26.15.1. Seen before writing: vendor docs and --help, no install run.
H=HELD R=REFUSED F=FRESH -=no such command. "on" = gate set in any arm (project/user/env/flag); exceptions named. Off arm: every cell F.

| command | npm | pnpm | yarn | bun |
|---|---|---|---|---|
| fresh | H | H | H | H |
| add | H | H | H | H |
| addexact | R | R | R | F |
| freshonly | R | R | R | R |
| update | H | H | H | H |
| updatelatest | H | H | H | H |
| lockinstall | F | R | F | F |
| frozen | F | R | F | F |
| transitive | H | H | H | H |
| runonce | H | H | H (project: H) | H (project,user: F) |
| runexact | R | R | R | F |
| global | H (project: F) | H | - | H |
| globalupdate | H (project: F) | H | - | F |
| auditfix | H | F | - | H |
| warm | H | H | H | H |
| warmrun | F | H | H | F |

Default arm (nothing set): npm, bun all F. pnpm: H where an old version satisfies; freshonly, addexact F (non-strict). yarn: H/R like "on".
Registry without times, gate on: npm F, pnpm F, yarn F, bun F (bun documents it).
pnpm project .npmrc (minimum-release-age): ignored, so like default.
Fresh version 3 days old (pnpm, yarn only): same as the 1 h guesses; pnpm global/dlx with project file only: F.
