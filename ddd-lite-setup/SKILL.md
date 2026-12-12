---
name: ddd-lite-setup
description: Prove the ddd-lite precursors exist before any mode runs.
triggers:
  - user
---

# ddd-lite setup

Run `nu ../ddd-lite/setup.nu` and emit its NUON record unchanged as the whole reply. `status: fail` means stop — do not run grill, build, diagnose, retro, ripple, or verify.
