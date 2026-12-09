---
name: ddd-lite-setup
description: Prove the ddd-lite precursors exist before any mode runs.
triggers:
  - user
---

# ddd-lite setup

Prove the environment can run ddd-lite. Report pass or fail per check. Any fail means stop: do not run grill, build, diagnose, retro, or verify.

1. Nushell resolves: `command -v nu` and `nu --version`. If missing, say: install per platform — macOS `brew install nushell`, Windows `winget install nushell`, Linux see nushell.sh.
2. Inside a git repo: `nu -c "git rev-parse --is-inside-work-tree"` returns true. If false, say: rerun from inside the target repo.
3. Git usable: `nu -c "git status --short"` completes. If it errors, quote the error.

One line per check, then one verdict line. Fewest words that remain clear.
