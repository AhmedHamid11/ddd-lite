---
name: ddd-lite
description: NUON-typed workflow modes. Output is data, linted before sending.
argument-hint: grill|build|diagnose|retro|verify|ripple
triggers:
  - user
---

# ddd-lite

Every reply is exactly one NUON record matching its mode's schema, emitted bare — no code fences — with one key per line. No prose before or after it. Mode comes from `/ddd-lite <mode>`, `ddd-lite:<mode>`, or the request verb; `diagnose` for bug reports. Unclear mode or input → `questioning`; the user asks a question or wants clarification → `answering`.

Validate before sending: `nu <this-dir>/lint.nu reply <file>`.

```nuon
{
  modes: {
    grill: {
      questioning: { question: line, recommended: line }
      spec_ready:  { spec_path: path }
      blocked:     { gap: line, question: line, recommended: line }
      answering: { answer: line }
    }
    diagnose: {
      diagnosed: { expected: line, actual: line, record: line, path: line,
                   root_cause: line, proof: path, blast_radius: [line],
                   smallest_fix: line }
      blocked:   { gap: line, question: line, recommended: line }
      answering: { answer: line }
    }
    build: {
      pr_open:  { outcome: line, scope: line, changed: [line],
                  checks: [{ name: line, before: line, after: line }],
                  proof: path, pr: url, open_decisions: [line] }
      blocked:  { gap: line, question: line, recommended: line }
      answering: { answer: line }
    }
    ripple: {
      mapped:   { change: line, surfaces: [line], test_paths: [line],
                  time_split: line,
                  edge_cases: [{ case: line, recommendation: line }] }
      blocked:  { gap: line, question: line, recommended: line }
      answering: { answer: line }
    }
    verify: {
      passed:       { doctor: bool, claims: [{ claim: line, evidence: path }],
                      bugs: [line], cleanup: line }
      failed:       { doctor: bool, claims: [{ claim: line, evidence: path }],
                      bugs: [line], cleanup: line }
      inconclusive: { doctor: bool, claims: [{ claim: line, evidence: path }],
                      bugs: [line], cleanup: line }
      blocked:      { gap: line, question: line, recommended: line }
      answering: { answer: line }
    }
    retro: {
      recorded: { causes: [{ cause: line,
                            kind: [enum navigation missing-check unclear-standard
                                   tool-friction missing-access bad-instructions] }],
                  lessons: [line], structural_fixes: [line] }
      blocked:  { gap: line, question: line, recommended: line }
      answering: { answer: line }
    }
    setup: {
      pass: { checks: [{ name: line, ok: bool, detail: line }] }
      fail: { checks: [{ name: line, ok: bool, detail: line }] }
    }
  }
}
```

Every record carries `mode: <mode>` and `status: <variant>` as its first two keys; the variant's fields complete it. Unknown keys are forbidden — the record is the whole reply.

## rules

1. Find facts through `nu -c`; the `dev-browser` CLI is the only exception, for UI driving and screenshots. Ask the user only for judgment.
2. Reproduce through the real user path before theorizing.
3. Prefer a structural fix over more prose.
4. After `spec_ready`, `mapped`, or `diagnosed`, stop until the user replies.
5. Retro lessons append through `nu <this-dir>/lint.nu reflib <file>` — the index file's format is enforced there, not here.
6. Build opens a PR unless the user forbids it.
