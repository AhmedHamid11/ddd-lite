# ddd-lite coding standards

Consolidated Core + Architecture principles, adapted from pstack (@poteto, cursor/plugins, MIT) — the standards every build and diagnose turn applies. Verification, Delegation and Meta principles are not listed here: verify mode, rules 7–9 and the retro loop already carry them.

## how to apply

- Steer by name: `apply <principle>. name the concrete decision it changed.` In build/diagnose records, name the principle behind each key decision and the specific choice it changed.
- Repo docs win: CLAUDE.md, DECISIONS.md, SPEC.md and project rules override these when they conflict.
- Skip anything tooling already enforces (apex-sanity, eslint, the test suite) — a standard that exists as a check is a check, not a reminder.
- A smell is a labelled heuristic, never a hard violation: say what it is and how to fix, then judge.

## core

1. **Laziness Protocol** — prefer deletion and the smallest change that solves the problem; resist over-abstraction and extra layers.
2. **Foundational Thinking** — name the core data structures and data shapes before writing any logic.
3. **Redesign from First Principles** — design a new requirement as if it had been there from day one, instead of patching it onto the old architecture.
4. **Attack the Premise** — after two failed fixes, write down the assumption both shared, test it directly, and only then make the next fix.
5. **Subtract Before You Add** — delete the obsolete adapters, dead code and accumulated baggage before piling on a new feature.
6. **Minimize Reader Load** — collapse unnecessary layers and hidden state so a reader holds less in their head.
7. **Outcome-Oriented Execution** — converge a rewrite directly on the target design, without keeping throwaway compatibility states.
8. **Experience First** — put the result the end user sees above the convenience of the implementation.
9. **Exhaust the Design Space** — with no precedent to follow, build two or three competing prototypes and pick from evidence; never take the first design blind.
10. **Build the Lever** — anything beyond a couple of obvious edits deserves a script, codemod or verification tool, leaving the agent the judgment calls.

## architecture

11. **Model the Domain** — encode recurring business rules in one structure instead of scattering them across if/else conditionals.
12. **Boundary Discipline** — validate and parse only at the system boundary, and trust strong types everywhere inside.
13. **Type System Discipline** — narrow types until illegal states cannot be represented at all.
14. **Make Operations Idempotent** — make retries converge on the same end state, so interruption and reruns are harmless.
15. **Migrate Callers Then Delete Legacy APIs** — migrate every caller and delete the old API completely in one wave, leaving no half-finished legacy behind.
16. **Separate Before Serializing Shared State** — when parallel tasks collide, remove the sharing first with an independent worktree or sandbox, and only then consider locks.