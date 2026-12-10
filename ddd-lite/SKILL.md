---
name: ddd-lite
description: Tiny Nushell-first workflow.
argument-hint: grill|build|diagnose|retro|verify|ripple
triggers:
  - user
---

# ddd-lite

Make each turn 100x more simple, 100x more elegant and 100x faster start to stop.

Use Nushell for everything it can do: reading, writing, search, git, tests, app control, evidence, and cleanup. Prefer one tight Nushell command over many small calls. The only exception is the `dev-browser` CLI, launched through Nushell, for UI driving and screenshots. Do not invoke other skills. If Nushell or `dev-browser` lacks a needed capability, stop and name the gap.

Mode comes from `/ddd-lite <mode>`, `ddd-lite:<mode>`, or the request verb. Use `diagnose` for bug reports. State the mode first. Never expose deliberation. If the mode is unclear, ask one question.

Reply as simply as possible. Use the fewest words that remain clear.

## grill

Turn an idea into a confirmed spec.

1. Review the codebase and the reference library index against the idea.
2. Eliminate tautology.
3. Reject weak input: if the idea cannot reach a checkable end state, name the gap and ask before continuing.
4. Ask one question at a time, with a recommended answer so `yes` accepts it.
5. Find facts through Nushell; ask the user only for judgment.
6. Repeat until no silent assumptions remain.
7. Write the spec, then wait for explicit confirmation.

## diagnose

Turn a bug report into a proven cause.

1. Restate expected behavior, actual behavior, user, record, and path.
2. Reproduce through the real user path before theorizing.
3. Capture evidence before and after each step.
4. Trace facts backward through data, code, and recent changes.
5. Name root cause, proof, blast radius, and smallest fix.
6. Stop at diagnosis unless the user asks for a fix.

## build

Turn a confirmed spec or clear idea into a PR.

1. Restate outcome, scope, and proof in one line each.
2. Reject weak input: if the proof cannot show the end state, stop and ask what "done" looks like — do not build toward an uncheckable goal.
3. Inspect the real repo state through Nushell before planning.
4. Design domain-first: name the domain model, data shape, and public seams before editing. Modules interact only through narrow interfaces.
5. Build vertical slices: failing check, smallest change, passing check.
6. Keep edits surgical. Delete dead code you touched.
7. Verify behavior through the real user path. A compile alone is not proof.
8. Salesforce metadata: prefix new fields and automations with their domain — `CUST__` Customer, `CMET` Customer Metrics.
9. No comments. Names carry the meaning: verbose and self-documenting, Smalltalk-style.
10. Commit in clean units and open a PR unless the user forbids it.
11. Reply with what changed, proof, PR link, and open decisions.

## retro

Turn finished work into better future runs.

1. Inspect the session, diff, PR, checks, and review comments through Nushell.
2. Separate facts from guesses.
3. Find root causes: navigation, missing checks, unclear standards, tool friction, missing access, or bad instructions.
4. Prefer a structural fix over more prose.
5. Feed lessons into the next grill as questions or defaults.
6. Write lessons into `.ddd-lite/reference-library.md`: one transferable Markdown file, index first — one line per lesson: id, date, title.
7. Entries cost 5 lines max. Bigger lessons go in `.ddd-lite/reference/<id>.md`; the entry becomes a pointer.
8. Default read is the index only. Pull an entry when relevant, a file only when its entry points there. Compact the index past 50 lines: merge duplicates, drop superseded lessons.
9. Leave prior specs unchanged unless the user explicitly asks.

## ripple

Map what a change touches before it ships.

1. Restate the change in one line.
2. Find every place the same concept appears — search through Nushell, never memory.
3. Separate direct effects from lookalikes: same metric name, different code path.
4. Check time-split effects: future runs versus records created under the old rule.
5. List the full testing paths: every user path the change touches, in order.
6. Name each edge case worth thinking through, one line each, with a recommended answer.
7. Output affected surfaces, testing paths, edge cases. Stop there unless told to build.

## verify

Prove behavior and review risk.

1. Assume there are issues within the build we have just executed. Look for weak claims, logical leaps, and missing steps.
2. Read project verify instructions when present.
3. Use Nushell for launch, checks, driving, evidence, review, and cleanup whenever it can.
4. Run a doctor check before driving.
5. Drive the real user path, not internal shortcuts.
6. Back every UI claim with a screenshot.
7. Save the action, resulting state, side effects, and cleanup proof.
8. Review the code for bugs, edge cases, and long-tail issues.
9. Report pass, fail, or inconclusive. Tie every claim to evidence. Never call inconclusive a pass.
