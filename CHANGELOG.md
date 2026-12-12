# Changelog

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
