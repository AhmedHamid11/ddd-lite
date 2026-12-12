#!/usr/bin/env nu

const skill_dir = path self .

def schema [] {
  open --raw ($skill_dir | path join SKILL.md)
  | lines
  | skip while {|l| $l != "```nuon" } | skip 1
  | take while {|l| $l != "```" }
  | str join "\n" | from nuon | get modes
}

def type-name [t] {
  if ($t | describe) == "string" { $t } else if ($t | describe) =~ "^list|^table" {
    if ($t | first) == "enum" { "enum" } else { "list" }
  } else { "record" }
}

def check [value, t, loc, --no-paths] {
  match (type-name $t) {
    "line" => {
      if ($value | describe) != "string" { [$"($loc): expected line, got ($value | describe)"] } else if ($value | str contains "\n") or (($value | str length) > 160) { [$"($loc): line must be one line, <=160 chars"] } else { [] }
    }
    "path" => {
      if ($value | describe) != "string" { [$"($loc): expected path"] } else if (not $no_paths) and (not ($value | path exists)) { [$"($loc): path does not exist: ($value)"] } else { [] }
    }
    "url" => {
      if ($value | describe) == "string" and ($value =~ "^https?://") { [] } else { [$"($loc): expected url"] }
    }
    "bool" => {
      if ($value | describe) == "bool" { [] } else { [$"($loc): expected bool"] }
    }
    "enum" => {
      if ($t | skip 1 | any {|v| $v == $value }) { [] } else { [$"($loc): ($value) not in ($t | skip 1 | str join ',')"] }
    }
    "record" => {
      if ($value | describe) !~ "^record" { [$"($loc): expected record"] } else {
        let want = $t | columns
        let got = $value | columns
        (if ($want | sort) != ($got | sort) { [$"($loc): keys ($got | sort | str join ',') != required ($want | sort | str join ',')"] } else { [] })
        | append ($t | transpose k vt | each {|kv|
            if ($kv.k in $got) { check ($value | get $kv.k) $kv.vt $"($loc).($kv.k)" --no-paths=$no_paths } else { [] }
          } | flatten)
      }
    }
    "list" => {
      if ($value | describe) !~ "^list|^table" { [$"($loc): expected list"] } else {
        $value | enumerate | each {|e| check $e.item ($t | first) $"($loc)[($e.index)]" --no-paths=$no_paths } | flatten
      }
    }
    _ => { [$"($loc): unknown type ($t)"] }
  }
}

def "main reply" [file: string, --no-paths] {
  let modes = schema
  let raw = open --raw $file
  let errors = try {
    let reply = $raw | lines | where {|l| not ($l | str trim | str starts-with "```") } | str join "\n" | from nuon
    let base = $reply | columns
    if "mode" not-in $base { error make {msg: "missing mode"} }
    if "status" not-in $base { error make {msg: "missing status"} }
    let mode = $reply.mode
    if $mode not-in ($modes | columns) { error make {msg: $"unknown mode ($mode)"} }
    let variants = $modes | get $mode
    if $reply.status not-in ($variants | columns) { error make {msg: $"status ($reply.status) not a ($mode) variant"} }
    let want = ($variants | get $reply.status | columns | prepend [status mode] | sort)
    let got = $base | sort
    if $want != $got {
      [$"top-level keys ($got | str join ',') != required ($want | str join ',')"]
    } else if not ($raw | lines | any {|l| $l | str trim | str starts-with "```nuon" }) {
      ["reply must be emitted inside a ```nuon code fence"]
    } else {
      ($variants | get $reply.status | transpose k t | each {|kv|
        check ($reply | get $kv.k) $kv.t $kv.k --no-paths=$no_paths
      } | flatten)
      | append (if ($reply | to nuon | str length) > 2000 { ["record >2000 chars: too verbose"] } else { [] })
    }
  } catch {|e| [$e.msg] }
  print { ok: ($errors | is-empty), errors: $errors }
  if not ($errors | is-empty) { exit 1 }
}

def "main reflib" [file: string] {
  let lines = open --raw $file | lines
  let body_start = $lines | enumerate | where {|l| $l.item =~ '^## ' } | get 0?.index | default ($lines | length)
  let head = $lines | take $body_start
  let entries = $lines | skip $body_start
  let index_lines = $head | skip 1 | where {|l| ($l | str trim) != "" }
  let index_ids = $index_lines | where {|l| $l =~ '^- ' } | each {|l| $l | split row ' | ' | get 0 | str substring 2.. }
  let errors = []
    | append (if ($lines | first | default "") != "# Reference library — index" { ["line 1 must be '# Reference library — index'"] } else { [] })
    | append (if ($index_lines | length) > 50 { [$"index has ($index_lines | length) lines, max 50"] } else { [] })
    | append ($index_lines | where {|l| $l !~ '^- [a-z0-9-]+ \| \d{4}-\d{2}-\d{2} \| .+$' } | each {|l| $"bad index line: ($l | str substring 0..70)" })
  let sections = $entries | enumerate | where {|l| $l.item =~ '^## ' }
    | each {|s| {line: ($s.index + $body_start + 1), head: $s.item} }
  let errors = $errors | append ($sections | where {|s| $s.head !~ '^## [a-z0-9-]+ — \d{4}-\d{2}-\d{2}$' }
      | each {|s| $"line ($s.line): bad entry header: ($s.head)" })
    | append ($sections | where {|s|
        ($s.head | parse '## {id} — {date}' | get 0?.id? | default "") not-in $index_ids
      } | each {|s| $"line ($s.line): entry has no index line: ($s.head)" })
  let bounds = $sections | get line | append (($lines | length) + 1)
  let errors = $errors | append ($sections | enumerate | each {|s|
      let next = $bounds | get ($s.index + 1)
      let body = $lines | slice ($s.item.line)..($next - 2) | where {|l| ($l | str trim) != "" } | length
      if $body > 8 { $"line ($s.item.line): entry body ($body) lines, max 8" } else { "" }
    } | where {|e| $e != "" })
  print { ok: ($errors | is-empty), errors: $errors }
  if not ($errors | is-empty) { exit 1 }
}

def "main diff" [file: string] {
  let added = open --raw $file | lines | where {|l| $l starts-with "+" and not ($l starts-with "+++") } | each {|l| $l | str substring 1.. }
  let errors = $added | enumerate
    | where {|l| $l.item =~ '^\s*(//|#|/\*|<!--)' }
    | each {|l| $"added comment line ($l.index + 1): ($l.item | str trim | str substring 0..60)" }
    | append ($added | where {|l| $l =~ '\b\w+__c\b' }
        | where {|l| $l !~ '\b(CUST|CMET|COMM|TSS|OS)__\w+__c\b' }
        | each {|l| $"custom field without domain prefix: ($l | str trim | str substring 0..80)" })
  print { ok: ($errors | is-empty), errors: $errors }
  if not ($errors | is-empty) { exit 1 }
}

def main [] {
  print "usage: nu lint.nu reply <file> [--no-paths] | reflib <file> | diff <file>"
  exit 2
}
