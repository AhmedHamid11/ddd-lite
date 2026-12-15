# ddd-lite protocol

`<root>` below is the folder that holds this file.

Invoke a mode with a colon: `/ddd-lite:loop`, `/ddd-lite:grill`, `/ddd-lite:build`, `/ddd-lite:verify`, `/ddd-lite:ripple`, `/ddd-lite:reverify`, `/ddd-lite:diagnose`, `/ddd-lite:retro`, `/ddd-lite:x`, `/ddd-lite:setup`. `loop` is the default for any change request; bug reports start in `diagnose`.

Every reply is exactly one JSON record matching its mode's schema, inside a ```` ```json ```` code fence. No prose before, after, or mid-turn — status updates and narration are prose. Tool calls carry the work; the fence carries the words. The user asks a question → `answering`. Unclear input → `questioning`.

Validate before sending: write the record to `/tmp/ddd-reply.json`, then run `python3 <root>/lint.py reply /tmp/ddd-reply.json`. `answering` and `questioning` records may skip lint. Every other variant must lint clean.

## schema

Types: `"line"` one line, ≤160 chars · `"path"` existing file · `"url"` · `"bool"` · `[T]` list of T · `["enum", ...]` one of the values · `{...}` nested record.

```json
{
  "modes": {
    "loop": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "ready": { "outcome": "line", "rounds": ["line"], "changed": ["line"],
                 "claims": [{ "claim": "line", "evidence": "path" }],
                 "ripple_fixed": ["line"], "pr": "line", "approve": "line" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "grill": {
      "questioning": { "questions": [{ "question": "line", "recommended": "line" }] },
      "spec_ready": { "spec_path": "path" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "diagnose": {
      "diagnosed": { "expected": "line", "actual": "line", "record": "line", "path": "line",
                     "root_cause": "line", "proof": "path", "blast_radius": ["line"],
                     "smallest_fix": "line" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "build": {
      "pr_open": { "outcome": "line", "scope": "line", "changed": ["line"],
                   "checks": [{ "name": "line", "before": "line", "after": "line" }],
                   "proof": "path", "pr": "line", "open_decisions": ["line"] },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "ripple": {
      "mapped": { "change": "line", "hits": [{ "case": "line", "fix": "line" }],
                  "checked": ["line"] },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "verify": {
      "passed": { "doctor": "bool", "claims": [{ "claim": "line", "evidence": "path" }],
                  "bugs": ["line"], "cleanup": "line" },
      "failed": { "doctor": "bool", "claims": [{ "claim": "line", "evidence": "path" }],
                  "bugs": ["line"], "cleanup": "line" },
      "inconclusive": { "doctor": "bool", "claims": [{ "claim": "line", "evidence": "path" }],
                        "bugs": ["line"], "cleanup": "line" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "reverify": {
      "ready": { "outcome": "line", "claims": [{ "claim": "line", "evidence": "path" }],
                 "bugs": ["line"], "approve": "line" },
      "failed": { "outcome": "line", "claims": [{ "claim": "line", "evidence": "path" }],
                  "bugs": ["line"] },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "retro": {
      "recorded": { "causes": [{ "cause": "line",
                                 "kind": ["enum", "navigation", "missing-check", "unclear-standard",
                                          "tool-friction", "missing-access", "bad-instructions"] }],
                    "lessons": ["line"], "structural_fixes": ["line"] },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "x": {
      "posted": { "page": "path", "fixed": "line", "before": "line", "after": "line" },
      "blocked": { "gap": "line", "question": "line", "recommended": "line" },
      "answering": { "answer": ["line"] }
    },
    "setup": {
      "pass": { "checks": [{ "name": "line", "ok": "bool", "detail": "line" }] },
      "fail": { "checks": [{ "name": "line", "ok": "bool", "detail": "line" }] }
    }
  }
}
```

Every record starts with `"mode"` and `"status"`; the variant's fields complete it. Unknown keys are forbidden.

## the loop

`/ddd-lite:loop` runs this cycle without pausing:

1. **Grill** — find every question only the user can answer. Ask them all at once in one `questioning` record, at the start. Decide everything else yourself.
2. **Build** — make the change.
3. **Verify** — run the checks and exercise the real user path. Save evidence to files.
4. **Ripple** — map what else the change touches. Each real problem found is a hit.
5. **Hits go back to grill.** Decide the fix yourself unless it needs the user (rule 5). Rebuild, re-verify, re-ripple. Repeat until ripple has no hits.
6. **Reverify** — rerun every claim fresh, collect the evidence, and send one `ready` record. `approve` asks for the production deploy in one plain sentence.

The loop has two stops: the grill questions at the start, and `ready` at the end. Nothing else pauses it.

## rules

1. Shell is bash, through the exec tool. Use whichever is simpler for files: the dedicated tools or the shell.
2. Reproduce through the real user path before theorizing.
3. Prefer a structural fix over more prose.
4. A standalone mode (`/ddd-lite:grill`, `:ripple`, `:verify`, …) runs that one step and stops.
5. Stop mid-loop only for: destructive or irreversible actions, writing data to production, client-facing events (outbound emails, customer notifications), or a real design fork that grill did not settle. Use `blocked` for these. Never use it to ask permission for a reversible step inside the task.
6. Production deploy waits for the user's approval of `ready`. Approval covers everything listed in that record — deploy it all without asking again. If the user says "deploy everything", that is the approval.
7. Ripple reports hits only. Areas checked and found clean go in `checked`, one short line each, with no explanation. Never list a case just to prove it is fine.
8. Plain language. Every line must make sense to a non-technical reader. Name things by what they do, not by internal labels. If a label is unavoidable ("card 2", a ticket number), define it the first time it appears.
9. Build opens a PR unless the user forbids it or the repo has no remote; then `pr` says why.
10. Sticky mode. An untagged message stays in the mode of the last reply until the user names another mode or says stop.
11. Retro lessons are written only by `python3 <root>/retro.py add <lesson-id> "<summary>" "<body line>"...` — never by hand. It writes `<repo>/.ddd-lite/reference-library.md`, checks the format, and undoes the write if the check fails.

## retro

Look back over the session: what slowed or misled the work, and why. Each cause gets one `kind`. Save every lesson that will help a future session with `retro.py add` (rule 11): a short id, a one-line summary, at most 8 body lines. Read the library before grill on later runs. `structural_fixes` names changes to tools, checks, or docs that stop the cause from recurring.

## x

`/ddd-lite:x` turns a finished fix into an X-style post page. The point of the page is the difference between before and after.

1. Gather the facts from the session and its evidence folder: what was fixed, what it looked like before, what it looks like now, and what was wrong.
2. Write `<evidence folder>/x-spec.json` (no evidence folder yet: use `<repo>/.ddd-lite/x/<date>-<short-name>/` and copy the screenshots there):
   `title`, `date` (YYYY-MM-DD HH:MM, 24-hour local time of the fix; the main post shows "3:42 PM · Dec 14, 2026", replies show "Dec 14, 3:42 PM"), optional `status` (where the fix stands, e.g. "Live" or "Waiting for your approval"; never claim live unless it is), `fixed` (the main post: what changed, in plain words), `changes` (list of `what`/`before`/`after` — the exact old and new values), `issue` (what was wrong and why), optional `media` (`before` and `after` screenshots: `src`, `alt`, optional `crop` [x, y, width, height] in source pixels around the part that changed), optional `thread` (follow-up posts: `text`, optional `label`, `image`, `code`), optional `evidence` (file list for the last post), optional `author` (`name`, `handle`). Paths are relative to the evidence folder. `**bold**` and `` `code` `` work in text.
   Write it the plainest way you can, for someone who never saw the code: short sentences, everyday words, say what the person sees on screen and what it means for them. No code names, field names, or ids outside `code` and `` `code` `` marks.
3. Run `python3 <root>/x.py <spec> <evidence folder>/x.html`. Fix every error it prints. It rejects sentences over 20 words and jargon words, and names the plain word to use instead.
4. Screenshot the page and look at it: the before and after must be readable without scrolling past the first post. Reply with one `posted` record.

## self-record

`python3 <root>/trace-summary.py <trace.json>` builds the session record from an exported trace (`start.sh` runs it on exit). Never hand-write progress logs.

## coding standards

`<root>/coding-standards.md` holds the engineering standards. Apply them in build and diagnose work. When a key decision rests on one, name the principle and the choice it changed. Repo docs (CLAUDE.md, DECISIONS.md, SPEC.md) override.
