# Changelog

## 2026-12-15 — ddd 2.4.0: grill first, ripple the spec, prove with pictures

The loop changed shape. It opens by grilling for the outcome and what done looks
like, unless the request already states both. It writes a spec to
`<thread folder>/spec.md`, ripples it, folds clear fixes back in, and ripples
again until nothing new turns up. Every recommendation it adopts is rippled
first. Then it builds, verifies once, and sends `ready`. The post-build ripple
and the second fresh rerun are gone from the loop; `/ddd:reverify` still runs on
its own. The loop never runs retro.

The loop stops mid-way only for a serious decision: one that replaces how a
process works, cannot be undone, or is a ripple hit with no clear simple fix.
Adding a check or a small step is decided and shown on the page.

Ripple hits now carry `impact`, `high` or `low`. The `ready` record's
`ripple_fixed` list became `ripples`, a list of `case`/`impact`/`fix`.

Every x page draws a graph: what changed on the left, what it touches on the
right, high impact in red and first. A page with no `ripples` key says the
check was not recorded; an empty list says nothing else is affected.

New `lint.py spec <file>` rejects a spec with no outcome, no done list, or no
ripples section. `lint.py reply` rejects a proof record whose page has no
picture and no real output.

## 2026-12-15 — ddd 2.3.0: one short name, proof as pages, central index

The plugin is now `ddd`: commands are `/ddd:<mode>` (was `/ddd-lite:<mode>`).
The GitHub repo keeps its name, `AhmedHamid11/ddd-lite`.

Every mode that shows proof (`verify`, `reverify`, `build`, `diagnose`, and
`loop`'s `ready`) now builds an x page and names it in `page`. `lint.py` rejects
a proof record without one, or whose page has no `x-spec.json` beside it.

Thread pages live in `<home>/threads/<date>-<short-name>/`, where `<home>` is
`$DDD_HOME` or `~/Documents/ddd`. `x.py` refreshes `<home>/index.html` on every
write, so refreshing that one page shows new threads. `x.py index` rebuilds it
by hand. The poster is always DDD; an `author` key is rejected.

The arrow at the top of a thread page now links back to the all-threads page.
The all-threads page shows a blue banner for threads added since your last
visit, and marks each new thread with a blue edge. Index pages hold 25 threads
each, with Newer and Older links, and show each thread's render time.

Per-repo reference library moved to `.ddd/`; traces to `~/Documents/ddd/traces/`.

## 2026-12-14 — x pages: plainer words, wider view

`x.py` now refuses writing that is not plain: sentences over 20 words, and
jargon words like "deploy" or "API" (it names the everyday word to use). Text
inside code marks is exempt. The reading column grew from 600 to 860 pixels with
bigger type, and the evidence list moved from a side box to the last post.

## 2026-12-14 — x mode, retro fixed

New `/ddd-lite:x`: writes a fix up as an X-style post page. The first post says
what was fixed and shows each changed value as a struck-through red Before next
to a green After, with cropped before/after screenshots under it. Replies explain
what was wrong and carry the proof. `x.py` renders it from a JSON spec.

Retro could not save lessons: the protocol said lessons "append through"
`lint.py reflib`, which only checks a file and never writes one, and no file was
named. New `retro.py add` writes `<repo>/.ddd-lite/reference-library.md`, runs
the same check, and undoes the write if it fails.

## 2026-12-14 — plugin, one loop, no Nushell

The skill is now an installable Devin plugin: `devin plugins install
AhmedHamid11/ddd-lite` exposes nine `/ddd-lite:<mode>` commands. Two modes are
new — `loop` (the default for change requests) and `reverify`. The loop runs
grill → build → verify → ripple, sending ripple hits back to grill until clean,
then reverify; it stops only at the opening grill questions and the final
`ready` record. Ripple reports hits only — clean surfaces are one line in
`checked`. Approval of `ready` covers the production deploy in full, no
re-asking. `answering` is now a list of plain lines.

Replies moved from NUON to JSON inside a ```json fence; the schema lives in
`PROTOCOL.md`. `lint`, `setup`, and `trace-summary` are Python (stdlib only);
Nushell is dropped entirely — requirements are python3 and git.


## 2026-12-12 — replies are data now

Mode replies are NUON records against a per-mode schema embedded in `SKILL.md`,
validated by `ddd-lite/lint.nu` before sending. Prose output instructions were
audited and replaced: ~60% of the old text is now enforced by parse or lint
instead of read-and-hope. Blinded ablation eval (31 runs): schema alone produced
identical refusals on insufficient input, so the never-guess prose rule was cut;
the remaining prose rules govern tool use, not reply shape.

Added: `lint.nu` (reply/reflib/diff checks), `setup.nu` (checks emit the record),
`eval-score.nu` (ablation harness). Context cost down 39% (5,729 B → 3,518 B).

## 2026-12-12 — add `answering` variant (bug)

Every mode only had deliverable statuses (`questioning`, `blocked`, deliverables).
A user asking for clarification mid-conversation forced the agent to jam the
answer into `question`/`recommended` — observed producing off-topic threads.
New variant on all six modes: `answering: { answer: line }`. Preamble routes
"the user asks a question or wants clarification" to it.

## 2026-12-12 — bare records, no code fences

Replies were landing inside markdown code blocks, making them scrollable boxes.
Spec now requires the record emitted bare with one key per line — parses
identically (NUON is whitespace-insensitive) but renders as readable text.

## 2026-12-12 — revert display rules

Bare/bold emission reverted after a day of use: the user prefers the record
inside a code block. Spec is back to "one NUON record, no prose" — fences
allowed. `answering` variant stays; it was the real fix.

## 2026-12-12 — fence required, lint-enforced

Replies must now be emitted inside a ```nuon code fence — lint.nu strips the
fence before schema validation and fails replies without one.
