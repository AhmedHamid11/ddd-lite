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
