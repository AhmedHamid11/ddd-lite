---
name: coding-standards
description: Coding principles, module design and code smells. Use when planning, writing, refactoring, reviewing or debugging code.
---

# Coding standards

Find your phase. Apply its rules. Format: **Name**: when → do.

## Always

- Tooling already enforces it → skip it.
- Key decision made → log `<name> → <choice it changed>`.

## Conflicts

Rules clash → higher wins:

1. Repo docs
2. Correct result for the user
3. Deep modules, small interfaces
4. Smallest change
5. Smells

## Plan

- **Foundational Thinking**: before logic → define data shapes.
- **Redesign from First Principles**: new requirement → design as if it existed on day one.
- **Experience First**: trade-off → user's result over implementer's convenience.
- **Exhaust the Design Space**: no precedent → build 2–3 prototypes, pick on evidence.
- **Model the Domain**: recurring business rule → one structure, not scattered conditionals.

## Design modules

Goal: **deep** modules, meaning much behaviour behind a small interface.

Terms:
- **Interface**: all a caller must know: types, invariants, ordering, errors, config, performance.
- **Seam**: where an interface lives.
- **Adapter**: what fills a seam.

Rules:
- **Deletion Test**: unsure a module earns its place → imagine it gone. Complexity vanishes → cut it. Spreads to callers → keep it.
- **Real Seam**: adding a seam → need two adapters (production + test counts). One → skip it.
- **Test Surface**: testing → go through the interface. Must reach past it → reshape the module.
- **Injection**: needs a dependency → accept it, don't construct it.
- **Pure Results**: computing → return a result, don't mutate.
- **Deepening**: shallow modules → merge, test outcomes at the new interface, delete old tests.
- **Test Doubles**: local stand-in exists → use it. Your remote service → in-memory adapter. Third party → mock.
- **Design It Twice**: interface matters → sub-agents draft 3+ different designs; compare depth, locality (change stays in one place), seam.

## Build

- **Laziness Protocol**: any change → delete first, then the smallest change that works.
- **Subtract Before You Add**: new feature → clear dead code first.
- **Minimize Reader Load**: extra layers or hidden state → collapse.
- **Build the Lever**: more than a couple of obvious edits → script it.
- **Boundary Discipline**: external data → validate at the system edge, trust types inside.
- **Type System Discipline**: illegal state possible → make it unrepresentable.
- **Make Operations Idempotent**: can be retried → reruns reach the same end state.
- **Outcome-Oriented Execution**: rewrite → go straight to target, no throwaway compatibility.
- **Migrate Callers Then Delete Legacy APIs**: replacing an API → move every caller and delete it in one wave.
- **Separate Before Serializing Shared State**: parallel work collides → isolate before locking.

## Debug

- **Attack the Premise**: two failed fixes → test their shared assumption before a third.

## Review

Smells are judgment calls, never violations. Report `<label>: possible <smell> at <location> → <fix>`.

Labels:
- **fix now**: causes a bug or blocks this change.
- **note**: everything else.

Smells:
- **Mysterious Name**: name hides purpose → rename. No honest name → rethink the design.
- **Duplicated Code**: same logic twice → extract, share.
- **Feature Envy**: method uses another object's data most → move it there.
- **Data Clumps**: fields travel together → one type.
- **Primitive Obsession**: primitive as domain concept → small type.
- **Repeated Switches**: same cascade on same type → polymorphism or one map.
- **Shotgun Surgery**: one change, many files → gather into one module.
- **Divergent Change**: one module, many reasons to change → split by reason.
- **Speculative Generality**: built for no current need → delete, inline.
- **Message Chains**: `a.b().c().d()` → one method on the first object.
- **Middle Man**: mostly delegates → call the target directly.
- **Refused Bequest**: ignores most of what it inherits → composition.

Adapted from pstack (Lauren Tan) and mattpocock/skills, both MIT.
