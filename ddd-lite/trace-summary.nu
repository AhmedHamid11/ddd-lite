#!/usr/bin/env nu

def main [path: string] {
  let data = open $path
  let messages = $data.steps | each {|step|
    {
      step: $step.step_id
      source: $step.source
      message_chars: (($step.message? | default "") | str length)
      tools: (($step.tool_calls? | default []) | each {|call| $call.function_name } | str join ",")
    }
  }
  let rules = $data.steps
    | each {|step| $step.message? | default "" }
    | each {|message| $message | lines | where {|line| $line | str contains '<rule name=' } | parse '<rule name="{name}" path="{path}">' }
    | flatten

  print {
    session_id: $data.session_id
    steps: ($data.steps | length)
    prompt_tokens: $data.final_metrics.total_prompt_tokens
    completion_tokens: $data.final_metrics.total_completion_tokens
    cached_tokens: $data.final_metrics.total_cached_tokens
  }
  print "rules"
  print ($rules | table)
  print "steps"
  print ($messages | table)
}
