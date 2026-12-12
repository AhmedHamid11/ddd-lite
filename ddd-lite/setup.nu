#!/usr/bin/env nu

def ok-line [name: string, block: closure] {
  let r = try { do $block } catch {|e| $"ERR: ($e.msg)" }
  { name: $name, ok: (($r | describe) == "string" and ($r | is-not-empty) and not ($r =~ '^ERR')), detail: ($r | into string | str trim | str substring 0..80) }
}

def main [] {
  let checks = [
    (ok-line "nushell resolves" { nu --version })
    (ok-line "inside git repo" { git rev-parse --is-inside-work-tree | complete | get stdout })
    (ok-line "git status works" { git status --short | complete | get exit_code | into string })
  ]
  let checks = $checks | each {|c|
    if $c.name == "inside git repo" { $c | update ok ($c.detail == "true") | update detail (if $c.detail == "true" { "work-tree" } else { $c.detail }) } else if $c.name == "git status works" { $c | update ok ($c.detail == "0") | update detail $"exit ($c.detail)" } else { $c }
  }
  let out = { mode: setup, status: (if ($checks | all {|c| $c.ok }) { "pass" } else { "fail" }), checks: $checks }
  print ($out | to nuon)
  if not ($checks | all {|c| $c.ok }) { exit 1 }
}
