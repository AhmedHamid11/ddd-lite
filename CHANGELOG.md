# Changelog

## Unreleased — experimental: a dashboard for the flight controller (branch `tower-ui`)

`tower.py serve` opens one dashboard for every runway: the board with a count
of open questions on each flight, a chat with a channel for the tower and one
for each flight, a status history, and a list of the flights that have landed.
What you write there reaches the controller's terminal through `tower.py
listen`, and its answers and questions come back with `say` and `ask`. It is
off unless you ask for ui mode; the terminal board is unchanged.

## 2026-12-30 — ddd 2.21.0: fewer questions

The loop now asks you far less. It stops for only four kinds of decision: one
that cannot be undone, a write to production data, something sent to people
outside, and a choice about what the business does that nothing on hand
settles. Everything else it decides, builds, and shows on the page under
"Decisions made for you". Nothing is live before `ready`, so you can still
overrule any of it there.

- It never asks "should I fix it?" or "should I build this first?". A bug
  report runs the diagnosis and goes straight on to the fix, unless you called
  `/ddd:diagnose` by name.
- A ripple hit with no clear simple fix no longer stops the loop: it takes the
  fix that is easiest to undo and marks the hit high.
- An unclear request gets the most likely reading, said in one line, not a
  question.
- A business phrase it does not know is guessed from the closest field and
  listed as a guess. It asks only before a production write rests on it.
- It picks the default browser itself and writes it to `.ddd-config.json`.
- `loop.py question` now takes the kind of serious decision first and refuses
  anything else, so a permission question cannot block the loop.

Production deploy still waits for your yes on `ready`.

## 2026-12-27 — ddd 2.20.1: an answer is not buried under the board

In flight controller mode, a direct question now gets the answer as the whole
reply, with no board above or below it. The board comes back when a flight next
reports, lands, or needs your call, or when you say "board".

## 2026-12-25 — ddd 2.20.0: a board that fits one screen, workers on a lower model

The flight controller's board now prints as one fixed panel, like a departures
board: at most 20 lines and 100 columns. Flights that wait on someone come
first, long cells are cut with `…`, PR links shrink to `PR #41`, flights that do
not fit are counted in one line, and a question to you is never cut: questions print as their own numbered
table, each beside its recommendation, so you can answer by number, with a light line and a gap between them.
The board is held to the same plain words as the proof page: a question, a
recommendation, an unchecked line, or a wait or stop reason with a sentence over
20 words or a jargon word is rejected, and the plain word is named. The
preflight and ledger lines are no longer printed; they stay in `board.json` and
`flight.py status`.

The flight controller runs on the model you pick for the session, and its
workers no longer inherit it. Each worker starts on a lower model: Opus by
default, Haiku for a small mechanical ask, and never the controller's own.
`flight.py takeoff` prints that reminder above the worker's brief. A flight
that proves too hard for Haiku goes to Opus.

## 2026-12-23 — ddd 2.19.0: flight controller

New `/ddd:flight-controller` mode and `flight.py`. One session takes every
ask, gives each to its own worker running the loop, and is the only one that
puts work into the shared place (a sandbox, staging, or a shared branch). Each
ask is a flight: the worker builds on its own branch and opens its PR, the
controller lands it, and the same worker then verifies it there and builds its
proof page. `flight.py` keeps the ledger and refuses a step out of order;
`takeoff` warns when two flights touch the same files and prints the worker's
brief; `land` lists the earlier landings to re-check; every turn ends with a
board built from the ledger, and lint rejects a board that differs from it.

## 2026-12-23 — ddd 2.18.3: no more double replies

The stop hook compared the reply to `render.py`'s output character for
character, so padding in a table or a collapsed blank line blocked a reply the
user had already seen, and the agent then sent the whole thing a second time.
The match now compares only the words, and a real mismatch tells the agent to
send just the render output and its `ddd-record:` line, nothing else.

## 2026-12-21 — ddd 2.18.0: terms can apply to several objects

A term no longer has to mean one thing in one place. A column that exists on
several objects (a price book year on both the product and the quote line) is
now drafted as one shared term that applies to all of them, and asked about
once: "does it mean the same on all of them?". `ontology.py add --all` saves a
shared term, lookups of it never ask which one, and `split` turns it into one
entry per object if the meaning differs. Untouched guesses are regrouped on the
next `draft`; confirmed terms are kept.

## 2026-12-21 — ddd 2.17.0: PNG mode and the Claude Code port

Claude Code is now a first-class home for the harness. The plugin carries a
`.claude-plugin/plugin.json` and `hooks/hooks.json`, so Claude Code installs it
directly; the Devin files stay. The hooks read Claude Code's `Bash` results
(`stdout`), `realcheck.py` runs a live check with `claude -p` when it is
started from Claude Code, and rules 1 and 17 name the Claude Code tools.

PNG mode: a "PNG mode" checkbox in the plugin settings (off by default;
`"png": true` in `.ddd-config.json` where there is no checkbox). When on,
`x.py` writes a PNG of each page and the stop hook holds back a reply that
names a page without linking it. Needs Python Playwright with Chromium,
installed normally or under `~/.local/share/ddd-render`.

## 2026-12-21 — ddd 2.16.0: readable replies, no JSON on screen

Replies are now shown as structured Markdown: a heading, labelled fields,
and tables for lists of records. The agent still writes the record as JSON to
a file; the new `render.py` lints it and prints the Markdown, ending in a
`ddd-record: <path>` line. The stop hook re-renders that record and blocks a
reply that differs from it or has text after the line, so what you read is
exactly what was checked. `lint.py reply` no longer needs a code fence.

## 2026-12-21 — ddd 2.15.0: ontology (term map)

New `/ddd:ontology` mode and `ontology.py`. Each project keeps a term map in
`<repo>/.ddd/ontology.json`: a phrase ("gross profit", "product added during
the sales process"), the situation it is asked under, the fields it points to
(first wins), and the look-alike fields it is not. `draft` catalogs real fields
from SQL, Prisma, Django and SQLAlchemy models, and Salesforce field files;
`add` refuses a field missing from the catalog; `lookup`, `uses`, and `check`
read it. The loop looks phrases up at step 1, treats an unmapped phrase as an
open question at step 2, and checks `uses` for each changed field at step 4
(rule 18). Inspired by NVIDIA Auto Ontology, without its graph store or servers.

First run: `/ddd:ontology` is the full grill (`questions` ranks what the map is
unsure about, one round at a time, until nothing is left). A repo with no map
gets one drafted quietly on first use, and only the phrases the work touches
are asked about. `draft` guesses terms from money and status words, formulas,
and repeated column names, and spots renamed fields (`retarget` moves the
terms and logs why). Retro now runs `draft` and `report`, corrects the map, and
lists each correction in a new required `ontology_fixes` field.

## 2026-12-18 — ddd 2.14.0: philosophize report as plain text

The philosophize `reported` result is no longer a JSON record. It is one
plain-text report in a code block, so it reads cleanly in VS Code: Status,
Verdict, the five passes, numbered Changes with impact and pass, an optional
tradeoff grid, and the Approve line. `lint.py reply` checks that text. The
`metrics` and `workflow` fields and the per-change `why` and `breaks` fields
are gone from the report.

## 2026-12-17 — ddd 2.13.1: bb's built-in browser comes first

Rule 17 now names the built-in browser for bb: in a bb thread
(`BB_THREAD_ID` is set) browser work uses `bb browser-automation`, whichever
agent runs the thread. Devin's `browser_preview` and `browser_tab` apply
outside bb. The standalone `dev-browser` tool still runs only when
`.ddd-config.json` names it — never as a fallback, and never because a skill
for it is installed.

## 2026-12-16 — ddd 2.13.0: browser choice at setup

Browser work — opening pages, clicking, reading the screen, taking pictures
for proof — is now chosen per repo at setup: the first session that needs a
browser asks which to use and writes the answer to `.ddd-config.json`
(`"browser"`). The default is the agentic tool's built-in browser
(`browser_preview`, `browser_tab` in Devin). `dev-browser` runs only when the
config names it (rule 17).

## 2026-12-16 — ddd 2.12.0: tradeoff grid for complex decisions

When the loop stops for user input (`questioning` or `blocked`) on a choice
between multiple options that adds complexity, it now puts a markdown tradeoff
grid directly above the JSON record — options as columns, differing dimensions
as rows, with explicit **Ripples** and **Impact** (`high`/`low`) rows bubbled up.

## 2026-12-16 — ddd 2.11.0: philosophize cleanup

Applied the 10 philosophize audit improvements:

- Removed `/ddd:reverify` and `/ddd:setup` (plus `setup.py`).
- Moved Salesforce custom field prefixes and jargon terms out of `lint.py` and `x.py` into optional repo `.ddd-config.json`.
- Deleted dead `verdict == "safe"` fallback code in `loop.py`, stale `reflib`/`reference-library.md` lines in `README.md`, and dead Nushell matchers in `trace-summary.py`.
- Shared `learning.home()` across `learning.py`, `keepgoing.py`, and `x.py`.
- Closed all file handles with `with`-blocks so unit tests run with zero `ResourceWarning`s.
- Called `lint.py`, `x.py`, and `loop.py` in-process during unit tests to cut test time.
- Added a doc-and-skill sync test verifying `PROTOCOL.md`, `skills/*/SKILL.md`, and `README.md` match.
- Added automatic reply linting in `keepgoing.py` stop hook for non-`questioning` JSON records.

## 2026-12-16 — ddd 2.10.0: philosophize

New `/ddd:philosophize` audits a codebase with the five passes in order —
question, delete, simplify, speed up, automate. Each pass audits only what the
passes before it left standing. It never edits: it reports the change list with
a ripple for each change — what it touches and could break — plus a verdict on
how the audit went, a `why` for every change, a `workflow` line answering how
much the user's workflow improves, and metrics that name the place each number
improves — then waits for approval. `lint.py` rejects a report whose passes are missing or
out of order, whose changes are not in pass order, whose high-impact changes
are not listed first within a pass, or that names no metrics.

## 2026-12-16 — ddd 2.9.1: short replies

Plain answers are 3 to 5 short lines: the answer first, one next step last.
Prose before a final record is at most 2 lines.

## 2026-12-15 — ddd 2.9.0: harvest, one learning file, a leaner loop

Every lesson lands in one shared learning file. New `/ddd:harvest` gathers old
repo retro files, groups the loop lessons into themes with fixes, and the loop
reads its repo's lessons at the start. User questions get plain answers with no
record; one ripple is enough; only serious questions are recorded; a change
with nothing that runs can skip the proof page by saying why. New tools:
`stack.py merge` merges a PR stack in order, `realcheck.py` runs a live session
test and saves the transcript.

## 2026-12-15 — ddd 2.8.0: updates every 10 minutes while helpers work

Background helpers cannot talk to you, so the agent now speaks for them: while
a helper it started still runs, it waits in chunks of at most 10 minutes and
posts a one-line update after each — what is running, how long it has run, and
the latest sign of progress — instead of ending the turn. Holds in every mode.

## 2026-12-15 — ddd 2.7.0: the loop keeps going until a real stop

The loop no longer halts mid-work waiting for you to type "continue". A turn
ends only with a ddd record; a one-line status update mid-turn is fine. A new
plugin hook watches each loop step's ledger, and a stop hook sends an
unfinished loop back to work when a turn ends without a record — once per
halt, so a second halt goes through and you can always stop it. The hooks
fail open; the wording is the backup.

## 2026-12-15 — ddd 2.6.0: atomic changes, one PR per atom

Every spec now needs an `## Atoms` section: one line for each atom, the smallest
change you can say in one plain sentence and undo on its own. `lint.py spec`
and the loop's ripple refuse a spec without one.

Build ships one PR per atom, one commit each. An atom that needs an earlier one
branches from that atom's branch, and its PR targets it; the title names the
atom number and the PR it stacks on. The `ready` and `build` records list the
atoms with their PRs instead of the old changed list and single PR line, and
lint checks the record against the spec. The proof page adds an "Atoms" post.

## 2026-12-15 — ddd 2.5.0: the loop is enforced

The loop's order is now checked by code. New `loop.py` records each step in
`<thread folder>/loop.json` and refuses one taken out of order:

- `start` must say whether a grill is needed, and why.
- `ripple` is refused while a grill question has no ripple verdict, or a serious
  one has no call from the user.
- `build` is refused until a ripple of the spec as it now stands adds nothing new.
- `verify` is refused before a build. `fail` reopens build. After `drift`, `pass`
  is refused until the changed spec is rippled clean.

`lint.py reply` rejects the loop's `ready` record unless the ledger beside its
page shows the loop verified, the spec unchanged since its clean ripple, a claim
for each "done looks like" line, and every ripple listed, high impact first.

What code cannot check: whether a decision really is safe or serious. The tool
requires a recorded verdict with what the ripple found, and the proof page links
the ledger so you can review it. `loop.json` is written only by `loop.py`.

## 2026-12-15 — ddd 2.4.1: the grill no longer stops to ask

The loop first decides whether a grill is needed; a simple, clear request skips
it. In the grill the loop answers its own questions: it writes a recommendation
for each, ripples it, and adopts it when it is safe. Only a serious decision goes
to the user. The loop now stops only for a serious decision and `ready`.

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
