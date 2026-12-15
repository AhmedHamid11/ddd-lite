# ddd-lite

A tiny workflow harness for Devin: grill, build, verify, ripple, reverify — one loop, typed replies.

## Install

```bash
devin plugins install AhmedHamid11/ddd-lite
```

From a local clone:

```bash
devin plugins install --local /path/to/ddd-lite -y
```

Requires python3 and git. No Nushell.

## Commands

| Command | Purpose |
|---------|---------|
| `/ddd-lite:loop` | full loop: grill, build, verify, ripple until clean, then reverify with proof and ask for prod approval |
| `/ddd-lite:grill` | ask all questions only the user can answer, then write the spec |
| `/ddd-lite:build` | implement, run checks, open a PR with evidence |
| `/ddd-lite:verify` | run checks and the real user path, report claims with evidence files |
| `/ddd-lite:ripple` | map what else a change touches; report only real problems |
| `/ddd-lite:reverify` | rerun every claim fresh, show all proof, ask for prod approval |
| `/ddd-lite:diagnose` | reproduce a bug through the real user path and find the root cause |
| `/ddd-lite:retro` | record causes, lessons, and structural fixes from a session |
| `/ddd-lite:x` | turn a finished fix into an X-style post page that shows before vs after |
| `/ddd-lite:setup` | prove python3 and git work before any mode runs |

`loop` is the default for any change request; bug reports start in `diagnose`.

## The loop

`loop` runs grill → build → verify → ripple without pausing. Ripple hits go back
to grill and the cycle repeats until ripple is clean; then reverify reruns every
claim and sends one `ready` record that asks for the production deploy. The loop
has two stops: the grill questions at the start, and `ready` at the end.

## How it runs

- Every reply is exactly one JSON record inside a ```` ```json ```` code fence — no
  prose around it. The schema lives in `PROTOCOL.md` as a ```json block.
- `lint.py` validates a reply before it is sent:
  `python3 lint.py reply <file>` checks required keys, closed status enums,
  line-length caps, and that `path` values exist on disk.
  `lint.py reflib <file>` enforces the reference-library format;
  `lint.py diff <file>` rejects added comments and custom fields without a
  domain prefix.
- `setup.py` emits the setup-check record itself — the setup skill just runs it.
- `retro.py add` writes lessons to `.ddd-lite/reference-library.md` in the repo and
  undoes the write if the format check fails.
- `x.py <spec.json> <out.html>` renders the X-style fix page; it rejects unknown
  keys, missing images, crop boxes outside the image, sentences over 20 words,
  and jargon words (it names the plain word to use).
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
to `~/Documents/ddd-lite-traces/` for review.

## License

MIT — copyright (c) 2026 Ahmed Hamid. See [LICENSE](./LICENSE).
