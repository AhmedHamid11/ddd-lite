# ddd protocol

`<root>` below is the folder that holds this file. `<home>` is `$DDD_HOME` if set, else `~/Documents/ddd`.

Invoke a mode with a colon: `/ddd:loop`, `/ddd:grill`, `/ddd:build`, `/ddd:verify`, `/ddd:ripple`, `/ddd:diagnose`, `/ddd:retro`, `/ddd:x`, `/ddd:harvest`, `/ddd:philosophize`, `/ddd:ontology`, `/ddd:flight-controller`. `loop` is the default for any change request; bug reports start in `diagnose`. An untagged bug report does not stop at the diagnosis: once the root cause is proven, run the loop for its smallest fix in the same turn, with the diagnosis as the loop's first decision. "Should I fix it?" is never asked. `/ddd:diagnose` by name still stops at `diagnosed` (rule 4).

A turn that delivers a mode's result, asks for a decision, or stops ends with exactly one record matching its mode's schema, shown to the user as readable Markdown (see "validate and show"), with nothing after its `ddd-record:` line. The one exception is the philosophize `reported` report, which is plain text in a code block (see philosophize). Mid-turn, between tool calls, a one-line plain status update is allowed; it never ends the turn. Tool calls carry the work; the record carries the answer. A question from the user gets a plain-words answer with no record: 3 to 5 short lines, the answer first, one next step last. Prose before a final record is at most 2 lines, except a tradeoff grid before a `questioning` or `blocked` record (rule 16). Never put the answer, its questions, or its grid in a message sent before the render command: write the record file, run render.py, and let the final message be its output. Any reply text sent before that command is shown to the user as a second reply. Unclear input: take the most likely reading, say which one in one line, and go on. Use `questioning` only when the readings lead to different builds and nothing in the request, the lessons, the term map, or the live system settles it.

Background helpers cannot talk to the user, so you speak for them. While any helper you started is still running, do not end the turn unless you are at a real stop. Wait in chunks of at most 10 minutes (for example a blocking read with a 600-second timeout). After each chunk, post a one-line status update: what is running, how long it has run, and the latest sign of progress. Then wait again. This holds in every mode.

Validate and show: write the record as JSON to `/tmp/ddd-reply.json`, then run `python3 <root>/render.py /tmp/ddd-reply.json`. It lints the record (`questioning` records skip lint), prints it as Markdown ending in a `ddd-record: <path>` line, and prints the errors instead when it fails; fix them and run it again. The final message is that output pasted unchanged, with nothing after it, so the user sees the record and never the JSON. The stop hook re-renders the record named on the last line and blocks a message that differs from it. `python3 <root>/lint.py reply <file>` still checks a record alone. The philosophize `reported` report is plain text: save the whole report to a file and lint it with `python3 <root>/lint.py reply <file>`, which checks it as text; it skips `render.py` and the `ddd-record:` line.

## schema

Types: `"line"` one line, ≤160 chars · `"path"` existing file · `"page"` existing x `.html` file with its `x-spec.json` beside it · `"url"` · `"bool"` · `[T]` list of T · `["enum", ...]` one of the values · `{...}` nested record.

```json
{
  "modes": {
    "loop": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "ready": { "outcome": "line", "rounds": ["line"],
                 "atoms": [{ "atom": "line", "pr": "line" }],
                 "claims": [{ "claim": "line", "evidence": "path" }],
                 "ripples": [{ "case": "line", "impact": ["enum", "high", "low"], "fix": "line" }],
                 "approve": "line", "page": "page", "thread": "path" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "grill": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "spec_ready": { "spec_path": "path" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "diagnose": {
      "diagnosed": { "expected": "line", "actual": "line", "record": "line", "path": "line",
                     "root_cause": "line", "proof": "path", "blast_radius": ["line"],
                     "smallest_fix": "line", "page": "page" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "build": {
      "pr_open": { "outcome": "line", "scope": "line",
                   "atoms": [{ "atom": "line", "pr": "line" }],
                   "checks": [{ "name": "line", "before": "line", "after": "line" }],
                   "proof": "path", "open_decisions": ["line"], "page": "page" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "ripple": {
      "mapped": { "change": "line",
                  "hits": [{ "case": "line", "impact": ["enum", "high", "low"], "fix": "line" }],
                  "checked": ["line"] },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "verify": {
      "passed": { "doctor": "bool", "claims": [{ "claim": "line", "evidence": "path" }],
                  "bugs": ["line"], "cleanup": "line", "page": "page" },
      "failed": { "doctor": "bool", "claims": [{ "claim": "line", "evidence": "path" }],
                  "bugs": ["line"], "cleanup": "line", "page": "page" },
      "inconclusive": { "doctor": "bool", "claims": [{ "claim": "line", "evidence": "path" }],
                        "bugs": ["line"], "cleanup": "line", "page": "page" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "retro": {
      "recorded": { "causes": [{ "cause": "line",
                                 "kind": ["enum", "navigation", "missing-check", "unclear-standard",
                                          "tool-friction", "missing-access", "bad-instructions"] }],
                    "lessons": ["line"], "structural_fixes": ["line"], "ontology_fixes": ["line"],
                    "harvest_due": "bool" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "x": {
      "posted": { "page": "page", "fixed": "line", "before": "line", "after": "line" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "harvest": {
      "harvested": { "imported": "line",
                     "themes": [{ "theme": "line", "fix": "line",
                                  "where": ["enum", "loop", "script", "repo"],
                                  "status": ["enum", "open", "adopted", "skipped"] }],
                     "learning": "path" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "ontology": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "defined": { "project": "line", "catalog": "line",
                   "terms": [{ "term": "line", "when": "line", "fields": "line",
                               "status": ["enum", "confirmed", "drafted"] }],
                   "gaps": ["line"], "path": "path" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "philosophize": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    },
    "flight-controller": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "board": { "runway": "line", "preflight": "line",
                 "flights": [{ "flight": "line",
                               "state": ["enum", "building", "waiting", "built", "landed", "proven", "stopped"],
                               "saved": "line", "note": "line" }],
                 "earlier": "line", "unchecked": ["line"],
                 "questions": [{ "question": "line", "recommended": "line" }], "ledger": "path" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" }
    }
  }
}
```

Every record starts with `"mode"` and `"status"`; the variant's fields complete it. Unknown keys are forbidden.

## the loop

`/ddd:loop` hands the work to you. The user stays out of it except at the stops below. No build starts until the outcome and what done looks like are written down.

Every step is recorded with `python3 <root>/loop.py <step> <thread folder> ...` (thread folder: see "x"). It keeps the record in `<thread folder>/loop.json` and refuses a step taken out of order: it prints why and exits 1. A refusal is not a stop; do what it says and run the step again.

1. **Read lessons** — in the repo, run `python3 <root>/harvest.py lessons` and apply what fits. Then run `python3 <root>/ontology.py lookup "<phrase>"` for each business phrase in the request (rule 18). With no `<repo>/.ddd/ontology.json` yet, first run `python3 <root>/ontology.py draft` without announcing it. Record it: `loop.py start <folder> "<lesson ids used, or none apply>"`.
2. **Grill yourself** — list every open question, write your recommendation for each, and ripple it. A safe one is adopted without asking and listed under the spec's Decisions. A serious one (rule 5) is recorded with `loop.py question <folder> <kind> "<question>" "<recommendation>"` (`<kind>` is one of rule 5's four: `cannot-undo`, `production`, `sent-outside`, `business-rule`; a question that fits none is not a stop), sent to the user in one `questioning` record (serious ones together, each with your recommendation, preceded by a tradeoff grid when options add complexity — rule 16), and their call is recorded with `loop.py decide <folder> <number> "<their call>"`. A phrase with no term or a `drafted` term is an open question like any other: pick the field, list it under Decisions as a guess, and carry on. Only a write to production data makes it serious. A call the user makes about a term is saved with `ontology.py add` or `confirm`. A new question that comes up later in the loop is handled the same way.
3. **Spec** — write the spec (see "spec") and lint it. It carries the outcome, what done looks like, the decisions made for the user, and the ripples.
4. **Ripple the spec** — map what else the spec touches. Run `ontology.py uses <field>` for each field the spec changes; a term that points at it is a hit. Each hit gets an impact, `high` or `low` (rule 7). A hit with a clear simple fix: put the fix in the spec and ripple again. A hit with no clear simple fix: take the fix that is easiest to undo, mark the hit `high`, put it in the spec, and ripple again; the user sees it at `ready`. A serious decision (rule 5): back to the user (with a tradeoff grid when options add complexity — rule 16). Record the round: `loop.py ripple <folder>`. It refuses while a question is unsettled or the spec fails its check, and while the spec is newer than its last ripple.
5. **Build** — make the change the spec describes. Take the lazy path: the simplest change that keeps code quality high. First run `loop.py build <folder>`: it refuses until the spec's last ripple matches the spec as it now stands. Each atom is its own commit and its own PR. Branch each atom from main unless it needs an earlier atom's changes; then branch from that atom and target its PR there. Bookkeeping (version bump, changelog) rides on the last atom, never its own PR. Merge a stack with `stack.py merge` (see rules).
6. **Verify** — once, after the build. Run the checks and exercise the real user path end to end, taking pictures as you go. Open every picture and output yourself before calling a claim proven; check the real records, not a summary of them. If the build went beyond the spec, update the spec and ripple the difference first. A failed check goes back to build. Record the result: `loop.py verify <folder> pass|fail|drift`. `fail` reopens build; `drift` means the build went beyond the spec, and `pass` is then refused until the updated spec is rippled clean. A change to agent behaviour is exercised in a live session with `python3 <root>/realcheck.py "<prompt>" <out dir>`. Then build the proof page (rule 12).
7. **Ready** — send one `ready` record. `atoms` has one entry for each spec atom, each naming the atom and its PR link. `claims` has one entry for each "done looks like" line. `ripples` lists every hit, high impact first. `approve` asks for the production deploy in one plain sentence. `thread` names the thread folder. Lint rejects the record unless `loop.json` there shows the loop verified, the spec unchanged since its last ripple, an atom entry for each spec atom, a claim for each done line, and every ripple listed.

The loop stops only for a serious decision and `ready`. It never runs retro; the user runs `/ddd:retro` when they decide the work is done. Anything else is not a stop: say what you are doing in one line if it helps, then take the next step in the same turn. Never end a turn to wait for "continue".

## rules

1. Shell is bash, through the exec tool (`Bash` in Claude Code). Use whichever is simpler for files: the dedicated tools or the shell.
2. Reproduce through the real user path before theorizing.
3. Prefer a structural fix over more prose.
4. A standalone mode (`/ddd:grill`, `:ripple`, `:verify`, …) runs that one step and stops.
5. Stop mid-loop only for a serious decision. There are four kinds, and nothing else is one. `cannot-undo`: a destructive or irreversible action. `production`: writing data to production. `sent-outside`: anything that reaches people outside (outbound emails, customer notifications). `business-rule`: a choice about what the business does (who pays, which price applies, who sees what) where the options lead to different builds and nothing in the request, the lessons, the term map, or the live system settles it. Use `blocked` or `questioning` for these. Everything else is decided for the user: take your recommendation, list it under the spec's Decisions, and show it on the page under "Decisions made for you". Nothing is live before `ready`, so the user can overrule any of them there. This covers a change to how a process works when the request already asks for it, a ripple hit with no clear simple fix (take the fix easiest to undo), the order of the work, and any step that can be undone. Never ask a question whose recommended answer is "yes, do the thing you asked for": "should I fix it?", "should I build this first?", "may I test on a copy?" are not questions. Do it and say so.
6. Production deploy waits for the user's approval of `ready`. Approval covers everything listed in that record — deploy it all without asking again. If the user says "deploy everything", that is the approval.
7. Ripple reports hits only, each with an impact. `high`: it changes what someone sees or does, touches their data, or is hard to undo. `low`: it stays contained and the fix is simple. Areas checked and found clean go in `checked`, one short line each, with no explanation. Never list a case just to prove it is fine.
8. Plain language. Every line must make sense to a non-technical reader. Name things by what they do, not by internal labels. If a label is unavoidable ("card 2", a ticket number), define it the first time it appears.
9. Build opens one PR per atom unless the user forbids PRs or the repo has no remote; then each atom's `pr` says why.
10. Sticky mode. An untagged message stays in the mode of the last reply until the user names another mode or says stop.
11. Retro lessons are written only by `python3 <root>/retro.py add <lesson-id> "<summary>" "<body line>"...` — never by hand. They land in the shared learning file `<home>/learning.json`, and the readable `<home>/learning.md` is rewritten on every write.
12. Proof is always a page that shows the thing working. Every mode that presents proof — `verify` (any status), `build`, `diagnose`, and `loop`'s `ready` — first builds an x page for the same change with the `x` steps, then names it in `page`. The page carries pictures of the real user path working end to end; for a change with nothing on screen, the real output in a `code` post. A proof record fails lint without a page, or when its page has no picture and no output. A change with nothing that runs (wording or docs only) may skip the page: set `page` to `none: <why>`. A change to agent behaviour (skills, rules, hooks) runs: prove it with a live session test (see `realcheck.py`). In PNG mode (the plugin's "PNG mode" checkbox, or `"png": true` in `.ddd-config.json`), every reply that names a page also hands over its picture: copy the `.png` that `x.py` writes beside the page into the current project folder as `<thread name>.png` (never commit it) and put a clickable markdown link to it in the prose above the record.
13. `loop.json` is written only by `loop.py` — never by hand, and never to get past a refusal.
14. Helpers: give each helper its own files and name what it must not touch. Work that depends on other work runs after it, never beside it.
15. Check what is live before changing it: compare the running version with the repo first.
16. Tradeoff grid: whenever a `questioning` or `blocked` reply asks the user to choose between multiple options that add complexity, put a markdown comparison table directly above the rendered record (exempt from the 2-line prose cap). Use one column per option (`**A — <short name>**`, `**B — <short name>**`, ...) and one row per dimension that differs. Always include **Ripples** (what each option touches or could break) and **Impact** (`high` or `low`, bolding **high**) rows so ripples and impacts bubble up clearly.
17. The browser is chosen at setup: the first session that needs one in a repo without `"browser"` in `.ddd-config.json` takes the default without asking, writes it there, and says so in one line; the user changes it by editing that file. The default is the agentic tool's built-in browser: in a bb thread (`BB_THREAD_ID` is set), `bb browser-automation`, whichever agent runs the thread; in Devin outside bb, `browser_preview` for a local server and `browser_tab` for everything else; in Claude Code outside bb, the built-in browser or Claude in Chrome, whichever is connected. The standalone `dev-browser` tool runs only when the config names it — never as a fallback, and never because a skill for it is installed.

18. Terms: each project keeps its own term map in `<repo>/.ddd/ontology.json`, written only by `python3 <root>/ontology.py` and committed with the repo. Before touching a field the user named in business words ("gross profit", "a product added during the sales process"), look the phrase up. A term can apply in several places: one that means the same on every listed field is saved with `--all` ("applies to all"), and a lookup of it never asks which one. Only terms whose meaning differs by place get one entry per place. A `drafted` term is a guess: say so under Decisions, and have the user confirm it before data is written to production. A phrase with no term is drafted with `ontology.py add` from the closest field, without asking. A repo with no term map gets one drafted quietly on first use (`draft`); only a phrase that a production write rests on is asked about. The full grill is `/ddd:ontology`.

## ontology

`/ddd:ontology` builds or refreshes the term map for the project in the current folder. Existing projects start here. It writes `<repo>/.ddd/ontology.json` and the readable `ontology.md` beside it; every write goes through `ontology.py` (rule 18).

1. **Catalog** — run `python3 <root>/ontology.py draft`. It lists every real field it can find: SQL tables, Prisma models, Django and SQLAlchemy models, Salesforce field files. Anything it prints as `stale` is a term whose field is gone: fix or remove it. If it finds no fields, say so in `gaps` and take field names from the code, API docs, and exports instead.
2. **Collect phrases** — read what people say about the work: README and docs, CLAUDE.md, tests, UI labels, report and query names, commit and PR titles, and the repo's lessons (`harvest.py lessons`). List the business phrases that name a number, record, or step. Prefer phrases that are ambiguous or that appear in more than one place.
3. **Draft terms** — for each phrase, one `ontology.py add "<term>" --means "<plain meaning>" --when "<the situation it is asked under>" --field <field>...` per situation. List the field that wins first, or pass `--all` when the term means the same on every field listed (a column that exists on several objects, such as a price book year on both product and quote line). Add every look-alike field under `--not`, and everyday wordings under `--alias`. A field that fails the catalog check is refused: use the closest one it names. Draft terms stay `drafted`.
4. **Grill** — run `python3 <root>/ontology.py questions`. Send what it prints in one `questioning` record, each question with its recommendation (a tradeoff grid first when options add complexity, rule 16). Record every answer: `ontology.py confirm "<term>" --when "<situation>"` to accept a term, `ontology.py add ...` to change one, `ontology.py ignore "<term>" --when "<situation>"` for a guess that is not a business term, `ontology.py retarget <old> <new>` for a stale one, `ontology.py split "<term>"` when a shared term turns out to mean something different per object. A column found on several objects is drafted as one shared term and asked once: "does it mean the same on all of them?" Then run `questions` again and ask again. Stop when it prints `nothing left to ask`, or when the user says stop. Never confirm a term the user has not seen.
5. **Check** — run `python3 <root>/ontology.py check` and fix what it prints. Reply with one `defined` record: `catalog` says how many fields were found, `terms` lists each term with its situation, fields, and status, `gaps` lists phrases you could not place, and `path` is the `ontology.md` file.

Run it again after a schema change, after a term turns out wrong, or when `check` reports stale terms. A later run changes only what the new facts change.

## spec

The spec is `<thread folder>/spec.md` (thread folder: see "x"). Check it with `python3 <root>/lint.py spec <spec>` before any build. It has these sections:

- `## Outcome` — what the user gets, in plain words.
- `## Done looks like` — one `- ` line for each thing that must be true when the work is done. Each line must be checkable.
- `## Atoms` — one `- ` line for each atom: the smallest change you can say in one plain sentence and undo on its own while everything else still works. Each atom ships as its own PR.
- `## Decisions` — one `- ` line for each choice made for the user, with what its ripple found.
- `## Ripples` — one line for each hit: `- high | what it touches | fix` or `- low | what it touches | fix`. Write `None` when a ripple found nothing.

Standalone `/ddd:grill` runs loop steps 1 to 3 and stops with `spec_ready`.

## harvest

`/ddd:harvest` gathers the scattered retro lessons into the shared learning file and sorts them.

1. **Import** — run `python3 <root>/harvest.py import <thread folder>`: it backs up each old repo `reference-library.md` into the thread folder, adds the lessons it finds, then removes the old file.
2. **Classify** — for each unharvested lesson, decide: is it about the loop itself, or a fact about one repo? A loop lesson gets a theme with one concrete fix: `harvest.py theme <id> "<fix>" loop|script|repo`, then `harvest.py classify <repo> <id> loop <theme id>`. A repo fact stays a repo lesson the loop prints at start: `harvest.py classify <repo> <id> repo`.
3. **Done** — `harvest.py done` marks everything harvested once each lesson has a kind.
4. Reply with a `harvested` record listing the open themes, top first.

## retro

Look back over the session: what slowed or misled the work, and why. Each cause gets one `kind`. Save every lesson that will help a future session with `retro.py add` (rule 11): a short id, a one-line summary, at most 8 body lines. The loop reads lessons at step 1. Retro also corrects the term map (rule 18): run `python3 <root>/ontology.py draft` (it makes the map if the repo has none), then `python3 <root>/ontology.py report`. Fix everything `report` lists: `retarget` a renamed field, `add` or `confirm` a term the session taught, `ignore` a bad guess, and answer any open question this session already settled. `ontology_fixes` lists each correction in one plain line, with the reason; it is `[]` only when `report` found nothing and the session taught nothing. `structural_fixes` names changes to tools, checks, or docs that stop the cause from recurring. `harvest_due` comes from `retro.py`'s output; when it is true, tell the user plainly that lessons wait for a harvest.

## flight controller

`/ddd:flight-controller` turns this session into the flight controller: it takes every ask, gives each to its own worker running the loop, and is the only one that puts work into the shared place. It stays the controller until the user says stop (rule 10). Four words, used the same way every time:

- **Runway** — the one shared place all the work must reach: a sandbox, a staging site, or a shared branch.
- **Landing branch** — the one branch that always holds exactly what the runway holds. Every worker starts from it and every PR targets it.
- **Flight** — one ask, with the worker that carries it.
- **Board** — the list of every flight and where it stands.

Every step is recorded with `python3 <root>/flight.py <step> <flight folder> ...`. The flight folder is `<home>/flights/<date>-<short-name>/`. It keeps the record in `flight.json` and refuses a step taken out of order. `flight.json` is written only by `flight.py`. After a break or a summary of the session, run `flight.py status` and trust it over memory.

1. **Preflight** — once, before the first flight. Find what the runway holds now and which branch matches it (rule 15); compare the live copy with the repo, part by part, not from memory. If no branch matches, say what differs. Save the landing branch to the remote, so no work lives on one machine. List the other sessions that write to the same runway: ask each to hold, and to hand its work over as a flight. Record it: `flight.py open <folder> "<runway>" "<landing branch>" "<what the runway holds now>"`. An unknown runway is a `questioning` record.
2. **Takeoff** — one flight for each ask: `flight.py takeoff <folder> "<short plain name>" "<the ask, in the user's words>" <the files or folders it will touch>...`. It names every flight in the air that touches the same files and prints the worker's brief. Paste the brief unchanged, then add your own reading of the ask, marked as your reading, and what you already know. Give the worker its own worktree, and a lower model than your own: Opus by default, Haiku for a small mechanical ask. An ask that touches the same part as a flight in the air goes to that flight's worker as a further atom, or waits until that flight lands. The brief makes the worker's loop stop twice: at built, and at `ready`.
3. **Built** — the worker reports its thread folder and its PRs: `flight.py built <folder> "<name>" <thread folder> "<PR link, or none: why>"`. A worker's report is a claim: check its branch and its changed files in git before landing.
4. **Land** — one flight at a time. Bring the flight onto the landing branch, put that into the runway, and save the landing branch to the remote. Then `flight.py land <folder> "<name>"`: it lists the flights landed earlier. Check each is still on the runway, because a landing can wipe an earlier one. A flight that does not go on cleanly, or a landing the runway refuses, goes back to its worker; the controller does not patch it.
5. **Prove** — send the same worker back in to verify on the runway through the real user path, build its proof page, and report its `ready` record. Open the page and look at every picture yourself, then `flight.py prove <folder> "<name>"`. It refuses until the flight's own loop is verified and its page exists. Pass the `approve` line of each `ready` record to the user; production waits for their yes (rule 6).
6. **Board** — every turn that ends, ends with the board, except a turn that answers a direct question. Run `flight.py board <folder>`: it writes `board.json` from the ledger. Add `unchecked` (what nobody has looked at on the runway yet) and `questions`, then render that file. Lint rejects a board whose flights differ from the ledger. `render.py` prints the board as one panel that fits a screen: at most 20 lines, 100 columns. Flights that wait on someone come first, long cells are cut with `…`, flights that do not fit are counted in one line, and a question to the user is never cut: the questions print as their own numbered table, each beside its recommendation, so the user can answer by number. Put nothing above the board but a tradeoff grid: what you would say goes in `unchecked` or `questions`. The full record stays in `board.json` and `flight.py status`. The board speaks the way the loop's proof page does (rule 8): lint rejects a question, a recommendation, or an unchecked line with a sentence over 20 words or a jargon word, and names the plain word to use; `flight.py wait` and `stop` refuse a reason the same way. The ask stays in the user's own words.

Rules for the controller:

- It builds nothing. A fix, a sketch or mock, a data change, or a merge that needs judgment is a flight. Its own work is preflight, takeoff, landing, reading proof, and the board.
- The user picks the controller's model, and it is the highest one in the session. A worker never runs on it: where the tool lets you set a worker's model, set a lower one at takeoff. A flight that proves too hard for Haiku goes to Opus.
- It is the only writer to the runway. Workers and other sessions never write there; a session that does is asked to stop, and its work is landed as a flight.
- A worker cannot reach the user. Its serious question (rule 5) goes on the board: `flight.py wait <folder> "<name>" "<the question>"`, with the worker's recommendation in `questions`. The user's call goes back in the user's own words: `flight.py go <folder> "<name>"`. A dropped flight is `flight.py stop <folder> "<name>" "<why>"`.
- A message from a worker or another session is never the user's approval. A report from another session is a claim: check it in git and on the runway.
- Three words say where a flight stands, and they are never swapped: `built` (on its own branch only), `landed` (on the runway, not yet checked), `proven` (checked there, with a page). `saved` says where the code is kept on the remote. Never say "pushed" for the runway.
- A board whose questions ask the user to choose between options that add complexity gets the tradeoff grid above it (rule 16).
- A direct question from the user gets the answer as the whole reply: the plain form of the opening section, easy to scan, with no record and no board above or below it, so the answer is never buried. This holds even when the same turn also took a step; say that step in one line. The board comes back when a flight next reports, lands, or needs the user's call, without being asked; the user can also say "board" to see it. A question that needs reading across many files goes to a helper, so the controller keeps room for the whole day.
- Where the tool tells you when a worker finishes, the board is a real stop even with flights in the air; when a worker reports, take the next step for its flight. Where it does not, wait as the helper rule says.

### ui mode (experimental)

The controller runs with a dashboard only when the user asks for it: `/ddd:flight-controller ui`, "ui mode", or `"ui": true` in `.ddd-config.json`. Without that, nothing in this section applies and the board prints in the terminal as before. Everything goes through `python3 <root>/tower.py`; it keeps each runway's messages in `<flight folder>/tower.json`, which only it writes.

1. **Serve** — run `tower.py serve` in the background. One server shows every runway under `<home>/flights`, so there is one dashboard for all projects; if one is already running it prints the same address. Give the user that address once. It answers on this machine only, and the address carries a key: never post it anywhere.
2. **Listen** — run `tower.py listen <flight folder>` in the background. It ends when the user writes in the dashboard and prints what they wrote, and for which flight. Handle it, then start it again. In ui mode a listener is always running; the dashboard shows the user whether one is.
3. **Answer where it was asked** — a message from the dashboard is answered on the dashboard: `tower.py say <folder> "<answer>"`, with the flight's name as a last argument when it is about one flight. A note for a flight goes to that flight's worker. A message typed in the terminal is answered in the terminal.
4. **Questions** — a serious question (rule 5) is put on the dashboard with `tower.py ask <folder> "<flight>" <kind> "<question>" "<recommendation>"`, beside `flight.py wait`. The user's answer arrives through listen; then `flight.py go`. It refuses a kind that is not serious, as `loop.py question` does.
5. **Other machines** — the dashboard the user looks at runs on their own computer. A runway kept on a server they reach over ssh shows there once `tower.py serve` runs on that server and the user adds it: in the dashboard's Settings, or `tower.py server add <ssh name>`. The dashboard opens the ssh tunnel itself. On a server, start `serve` and `listen` as in steps 1 and 2 and tell the user to add the server; never open the port to the network.
6. **No board in the terminal** — the dashboard reads the ledger, and every `flight.py` step adds its line to the dashboard's history. A turn ends with one plain line, not the board. The plain-language rule (rule 8) holds for everything said or asked there.

## philosophize

`/ddd:philosophize <target>` audits a target — a codebase, a module, a folder, a process — with the five passes, in order. Each pass audits only what the passes before it left standing. It never edits: it ends with one `reported` report — the change list, in plain text — and waits. Approval hands the approved changes to the loop; the user may strike items first.

1. **Question** — for each requirement, feature, and part: why does it exist, who needs it, what breaks if it goes? A part whose reason nobody can name goes on the list.
2. **Delete** — every part pass 1 could not justify: dead code, unused flags, steps nobody needs.
3. **Simplify** — only what survives: merge duplicates, drop layers that add nothing, name things by what they do.
4. **Speed up** — shorten the cycle time of the work that remains.
5. **Automate** — last. A manual step earns automation only after it survived passes 1 to 4.

A later pass skips anything an earlier pass already listed: never simplify what should be deleted, never automate what should not exist. A pass that finds nothing says so in its `finding`.

The `reported` report is plain text in one code block, so it reads cleanly in VS Code. Use this layout, in this order:

````
<target title>
Status: reported

Verdict: <one plain line: how much the audit found to cut, and whether anything needs to come back>

Passes
  question    <finding>
  delete      <finding>
  simplify    <finding>
  speed-up    <finding>
  automate    <finding>

Changes
  1. <what to do, one plain sentence>
     impact: high  pass: question
  2. <what to do, one plain sentence>
     impact: low   pass: simplify

Tradeoff grid   (only when the user must choose between options; rule 16)
                A: <option>          B: <option>
Ripples         <what each touches or could break>
Impact          high                 high

Approve: <one plain sentence asking to apply the listed changes>
````

Every pass gets a line, even when it finds nothing: it says so in its finding. List changes in pass order, high impact first within a pass. Each change names its `pass` and its `impact` (high or low, rule 7). The tradeoff grid appears only when the user must choose between options, and it follows rule 16. `questioning` is for a missing or unclear target — the report itself is where every finding, serious or not, waits for the user's call.

## x

`/ddd:x` turns a change into an X-style post page. The point of the page is the difference between before and after. Every proof record uses this same page (rule 12).

1. Gather the facts from the session and its evidence: what was fixed, what it looked like before, what it looks like now, and what was wrong.
2. Thread folder: `<home>/threads/<date>-<short-name>/` (`<short-name>` is lowercase letters, digits, and dashes). Create it, copy in the screenshots and evidence files, then write `<thread folder>/x-spec.json`:
   `title`, `date` (YYYY-MM-DD), optional `status` (where the fix stands, e.g. "Live" or "Waiting for your approval"; never claim live unless it is), `fixed` (the main post: what changed, in plain words), `changes` (list of `what`/`before`/`after` — the exact old and new values), `issue` (what was wrong and why), optional `media` (`before` and `after` screenshots: `src`, `alt`, optional `crop` [x, y, width, height] in source pixels around the part that changed), optional `thread` (follow-up posts: `text`, optional `label`, `image`, `code`), optional `evidence` (file list for the last post), `ripples` (list of `what`/`impact`/`fix`, impact `high` or `low`; write `[]` when a ripple found nothing, and leave the key out only when no ripple ran). Paths are relative to the thread folder. `**bold**` and `` `code` `` work in text. The poster is always DDD; do not write an `author` key.
   The page draws its own graph from `changes` and `ripples`: what changed on the left, what it touches on the right, high impact in red and listed first.
   Write it the plainest way you can, for someone who never saw the code: short sentences, everyday words, say what the person sees on screen and what it means for them. No code names, field names, or ids outside `code` and `` `code` `` marks.
   Proof pages: each claim becomes a `changes` row — `what` is the claim, `before` is how it was before the fix (or "Not tested before" for a new check), `after` is how it is now. Show it working: `media` and `thread` images are pictures taken along the real user path, start to finish; with nothing on screen, put the real output in a `code` post. In the loop, copy the spec's ripples into `ripples`, add a post labelled "Decisions made for you" that lists each one, add a post labelled "Atoms" that lists each atom and its PR, and add `spec.md` and `loop.json` to `evidence`.
3. Run `python3 <root>/x.py <thread folder>/x-spec.json <thread folder>/x.html`. Fix every error it prints. It rejects sentences over 20 words and jargon words, and names the plain word to use instead. Each write also refreshes `<home>/index.html`, the one page that lists every thread; the user refreshes it to see new ones. In PNG mode it also writes a picture of the whole page beside it (`x.png`) and prints its path; give the link as rule 12 says, or if it prints `png skipped`, say why instead. With PNG mode off it writes no picture.
4. Screenshot the page and look at it: the before and after must be readable without scrolling past the first post. Reply with one `posted` record, `page` set to the `x.html` path.

## self-record

`python3 <root>/trace-summary.py <trace.json>` builds the session record from an exported trace (`start.sh` runs it on exit). Never hand-write progress logs.

## coding standards

`<root>/coding-standards.md` holds the engineering standards. Apply them when planning, designing, building, reviewing, or diagnosing work. When a key decision rests on one, log `<name> → <choice it changed>`. Repo docs (CLAUDE.md, DECISIONS.md, SPEC.md) override.
