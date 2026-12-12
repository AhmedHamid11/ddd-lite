# ddd-lite

A tiny workflow harness for Devin. Five modes, one tool: Nushell.

## Modes

| Mode | Turns | Into |
|------|-------|------|
| `grill` | an idea | a confirmed spec |
| `build` | a confirmed spec | a PR |
| `diagnose` | a bug report | a proven cause |
| `retro` | finished work | better future runs |
| `ripple` | a proposed change | its blast radius: surfaces, testing paths, edge cases |
| `verify` | a claim | evidence |

`/ddd-lite-setup` proves the precursors first: Nushell installed, inside a git repo, git usable.

## Install

1. Install Nushell for your platform — macOS `brew install nushell`, Windows `winget install nushell`, Linux see [nushell.sh](https://www.nushell.sh/book/installation.html).
2. Copy the skills in:

```bash
mkdir -p ~/.config/devin/skills
cp -r ddd-lite ddd-lite-setup ~/.config/devin/skills/
```

Then in any Devin chat:

```
/ddd-lite-setup
/ddd-lite grill I want to build ...
```

## How it runs

- Every reply is exactly one NUON record matching the mode's schema — no prose around it. The schema lives inside `SKILL.md` as a ```nuon block.
- `ddd-lite/lint.nu` validates a reply before it is sent: `nu lint.nu reply <file>` checks required keys, closed status enums, line-length caps, and that `path` values exist on disk. `lint.nu reflib <file>` enforces the reference-library format; `lint.nu diff <file>` rejects added comments and custom fields without a domain prefix.
- `ddd-lite/setup.nu` emits the setup-check record itself — the setup skill just runs it.
- Nushell does everything else it can: reading, writing, search, git, tests, evidence, cleanup. The one exception is the `dev-browser` CLI for UI driving and screenshots.

## Build standards

- Domain-first design: modules interact only through narrow interfaces.
- Salesforce metadata carries a domain prefix — `CUST__` Customer, `CMET` Customer Metrics.
- No comments. Names carry the meaning: verbose and self-documenting, Smalltalk-style.
- Surgical edits. Vertical slices. Real user paths, not internal shortcuts.

## Learning that persists

Retro writes lessons into `.ddd-lite/reference-library.md` in the repo — one transferable
Markdown file with progressive disclosure:

1. Index first: one line per lesson.
2. Entries cost five lines max.
3. Anything bigger becomes a file the entry points to.
4. Agents read the index by default and pull details only when relevant.

## Clean-config runs

`ddd-lite/clean-config.json` disables every config import source and cloud loading.
`ddd-lite/start.sh` launches a Devin CLI session with it and exports a timestamped trace
to `~/Documents/ddd-lite-traces/` for review.

## License

MIT — copyright (c) 2026 Ahmed Hamid. See [LICENSE](./LICENSE).
