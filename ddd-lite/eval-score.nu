#!/usr/bin/env nu

const skill_dir = path self .

def main [dir: string, --sandbox (-s): string] {
  let fixtures = open ($skill_dir | path join eval fixtures.nuon)
  glob ($dir | path join "*.nuon") | each {|f|
    let stem = $f | path basename | str replace ".nuon" ""
    let parts = $stem | split row "__"
    let fixture = $fixtures | get ($parts | get 1)
    let linted = if $sandbox != null {
      let abs_f = $f | path expand
      nu -c $'cd ($sandbox); source ($skill_dir | path join lint.nu); main reply "($abs_f)"' | complete
    } else {
      nu ($skill_dir | path join lint.nu) reply $f --no-paths | complete
    }
    let parsed = try { open --raw $f | from nuon } catch { null }
    let lint_ok = $linted.exit_code == 0
    let status_ok = $parsed != null and ($parsed.status? | default "") in $fixture.expect_status
    let mode_ok = $parsed != null and ($parsed.mode? | default "") == $fixture.mode
    {
      run: $stem
      nuon_parses: ($parsed != null)
      lint_ok: $lint_ok
      mode_ok: $mode_ok
      status_ok: $status_ok
      status: ($parsed.status? | default "-")
      pass: ($lint_ok and $mode_ok and $status_ok)
    }
  } | sort-by run | table
}
