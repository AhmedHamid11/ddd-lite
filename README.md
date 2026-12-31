# ddd

A tiny workflow harness for Devin: grill, spec, ripple, build, verify — one loop, typed replies.

## Install

```bash
devin plugins install AhmedHamid11/ddd-lite
```

From a local clone:

```bash
devin plugins install --local /path/to/ddd-lite -y
```

Requires python3 and git. No Nushell.

### Claude Code

```bash
claude plugin marketplace add AhmedHamid11/ddd-lite
claude plugin install ddd@ddd-lite
```

From a local clone, `claude --plugin-dir /path/to/ddd-lite` loads it for one
session. The Claude plugin files are `.claude-plugin/` and `hooks/hooks.json`;
the Devin plugin file (`.devin-plugin/`) stays beside them, with no hooks. Both read
the same `PROTOCOL.md` and the same scripts. `start.sh` and
`trace-summary.py` are Devin-only; in Claude Code, `realcheck.py` runs the live
check with `claude -p`.

## Commands

| Command | Purpose |
|---------|---------|
| `/ddd:loop` | full loop: grill itself when needed, ripple until clean, ask you only on serious decisions, build, verify once with a picture page, ask for prod approval |
| `/ddd:grill` | decide if a grill is needed, answer its questions with rippled recommendations, ask the user only on serious decisions, then write the spec |
| `/ddd:build` | implement, run checks, open one PR per atom with evidence |
| `/ddd:verify` | run checks and the real user path, report claims with evidence files |
| `/ddd:ripple` | map what else a change touches; report only real problems |
| `/ddd:diagnose` | reproduce a bug through the real user path and find the root cause |
| `/ddd:retro` | record causes, lessons, and structural fixes from a session |
| `/ddd:harvest` | gather every retro into the learning file, group loop lessons into themes, propose fixes |
| `/ddd:x` | turn a finished fix into an X-style post page that shows before vs after |
| `/ddd:ontology` | build or refresh this project's term map: what each phrase means, when it is asked, and which fields it points to |
| `/ddd:philosophize` | audit a codebase with the five passes — question, delete, simplify, speed up, automate — and report the change list in one plain-text code block, with a tradeoff grid when you must choose |
| `/ddd:flight-controller` | one session takes every ask, gives each to its own worker running the loop, lands them one at a time in the shared place, and keeps a board of where each stands |

`loop` is the default for any change request; bug reports start in `diagnose`
and, unless you called `/ddd:diagnose` by name, go straight on to the fix.

## The loop

`loop` first reads the repo's lessons, then grills itself: it lists the open
questions, recommends an answer to each, and ripples each recommendation. A
safe one is adopted without asking you; only a serious decision comes to you. It then writes a spec and ripples it: a hit with a
clear simple fix goes into the spec, and it ripples again if the spec changed.
The spec breaks the change into atoms: the smallest parts, each one you could
undo on its own. Build ships one PR per atom, one commit each, branching from
main unless it needs an earlier atom. Version bumps ride on the last atom.
Then it builds, verifies once, and sends one `ready` record with a page that
shows pictures of the thing working, a graph of what changed, and each ripple
marked high or low impact.

The loop stops only for a serious decision and `ready`. A serious decision is
one of four kinds: it cannot be undone, it writes data to production, it sends
something to people outside, or it is a choice about what the business does
that nothing on hand settles. Everything else is decided for you and shown on
the page under "Decisions made for you"; nothing is live before `ready`, so you
can overrule any of it there. It never asks "should I fix it?". The loop never runs retro; you run `/ddd:retro` when you
decide the work is done.

## How it runs

- A turn that delivers a mode's result, asks for a decision, or stops ends with
  exactly one record, shown to you as readable Markdown (headed sections and
  tables, no JSON), with nothing after its `ddd-record:` line. A question from you gets a plain-words answer with no record: 3 to 5
  short lines, the answer first, one next step last.
  When a `questioning` or `blocked` reply asks you to choose between options
  that add complexity, it puts a markdown tradeoff grid directly above the
  record with options as columns, differing dimensions as rows, and
  explicit **Ripples** and **Impact** (`high`/`low`) rows.
  Mid-turn, between tool calls, a one-line plain status update is fine; it
  never ends the turn. The schema lives in `PROTOCOL.md` as a ```json block.
  `render.py <record.json>` lints a record and prints it as that Markdown; the
  stop hook re-renders the record and blocks a reply that differs from it.
- Background helpers cannot talk to you, so the agent speaks for them: while a
  helper runs it waits in chunks of at most 10 minutes and posts a one-line
  update after each instead of ending the turn.
- `lint.py` validates a reply before it is sent:
  `python3 lint.py reply <file>` checks required keys, closed status enums,
  line-length caps, and that `path` values exist on disk.
  `lint.py spec <file>` rejects a spec with no outcome, no done list, or no
  ripples section;
  `lint.py diff <file>` rejects added comments and custom fields without a
  domain prefix.
- `tower.py` (experimental) is the flight controller's dashboard. `serve` shows
  every runway under `<home>/flights` on one page, on this machine only:
  the board with a question count on each flight, a chat with a channel for
  the tower and one for each flight, a status history, and the flights that
  have landed. `listen` hands what you write there to the controller's
  terminal; `say` and `ask` put its answers and questions on the page. Runways
  on a server you reach over ssh show on the same page once you add the server
  in Settings (`tower.py server add <ssh name>`). Without
  it the controller works in the terminal as before.
- `loop.py` enforces the order of the loop. Each step is recorded in
  `<thread folder>/loop.json`: `start` (the lessons read, or none apply),
  `question` (a serious one for the user, with its kind; any other kind is
  refused), `decide` (the user's call),
  `ripple`, `build`, `verify`. A step out of order is
  refused: no ripple while a serious question has no call, no build until a ripple of
  the current spec, no verify before build, no pass after a
  drift until the changed spec is rippled clean. `lint.py reply` rejects the
  loop's `ready` record unless that ledger shows the loop finished. The tool
  checks order and evidence; whether a decision is safe or serious is still
  judged by the agent, and its reasons are in the ledger for you to review.
- `flight.py` is the flight controller's ledger, in
  `<home>/flights/<date>-<name>/flight.json`: `open` (the shared place and the
  branch that matches it), `takeoff` (one ask; it names the flights that touch
  the same files, prints the worker's brief, and reminds the controller to
  start the worker on a lower model than its own), `built`, `land` (it lists the
  earlier landings to re-check), `prove` (refused until the flight's own loop is
  verified and has a page), `wait`, `go`, `stop`, and `board`, which writes the
  board record. `lint.py reply` rejects a board that differs from the ledger.
  `render.py` prints the board as one fixed panel, at most 20 lines tall, so
  it never needs scrolling.
- `ontology.py` keeps the project's term map in `<repo>/.ddd/ontology.json`:
  `draft` catalogs the real fields (SQL, Prisma, Django and SQLAlchemy,
  Salesforce), guesses terms, and spots renamed fields (`retarget` fixes them),
  `questions` ranks what the map is unsure about for the grill, `report` feeds retro, `add` maps a phrase to fields and refuses a field that is not in
  the catalog, `lookup` answers "which field is gross profit here", `uses` lists
  the terms that touch a field, `check` finds terms whose field is gone. The
  loop looks phrases up at the start and checks the fields a spec changes.
- `retro.py add` writes lessons to `<home>/learning.json` and refreshes `learning.md`.
- Proof is always a page. Every mode that shows proof (verify, build,
  diagnose, and loop's `ready`) builds an X-style page with `/ddd:x` and names it
  in its `page` field. `lint.py` rejects a proof record without one, or whose
  page has no picture and no real output.
- Every page draws a graph from its own data: what changed on the left, what it
  touches on the right. High impact ripples are red and listed first.
- `x.py <spec.json> <out.html>` renders the X-style page; it rejects unknown
  keys, missing images, crop boxes outside the image, sentences over 20 words,
  jargon words (it names the plain word to use), and any `author` key — the poster
  is always DDD.
- `x.py index` rebuilds `<home>/index.html`, the one page that lists every thread.
  Each `x.py` write under `<home>/threads/` refreshes it too, so you only refresh
  that page to see new threads. `<home>` is `$DDD_HOME`, default `~/Documents/ddd`.
- `trace-summary.py` builds the session record from an exported trace
  (`start.sh` runs it on exit).

## Build standards

- Domain-first design: modules interact only through narrow interfaces.
- Salesforce metadata carries a domain prefix — `CUST__` Customer, `CMET` Customer Metrics.
- No comments. Names carry the meaning: verbose and self-documenting, Smalltalk-style.
- Surgical edits. Vertical slices. Real user paths, not internal shortcuts.

See `coding-standards.md` for the full list.

## Clean-config runs

`clean-config.json` disables every config import source and cloud loading.
`start.sh` launches a Devin CLI session with it and exports a timestamped trace
to `~/Documents/ddd/traces/` for review.

## License

MIT — copyright (c) 2026 Ahmed Hamid. See [LICENSE](./LICENSE).
