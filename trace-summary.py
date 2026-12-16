#!/usr/bin/env python3
"""Builds the structured self-record of a session from its exported trace, so
the agent never hand-writes progress logs. Writes <trace>.record.json."""
import json
import re
import sys
from collections import Counter


def first_line(s):
    s = str(s)
    for l in s.splitlines():
        if l.strip():
            return l[:160]
    return ""


def main(path, print_only):
    with open(path) as trace_file:
        data = json.load(trace_file)
    steps = data.get("steps", [])
    calls = []
    for s in steps:
        results = (s.get("observation") or {}).get("results") or []
        for c in s.get("tool_calls") or []:
            out = ""
            for r in results:
                if r.get("source_call_id") == c.get("tool_call_id"):
                    out = str(r.get("content", ""))
                    break
            calls.append({"step": s.get("step_id"), "tool": c.get("function_name"),
                          "args": c.get("arguments") or {}, "out": out})
    execs = []
    for c in calls:
        if c["tool"] != "exec":
            continue
        m = re.search(r"Exit code: (-?\d+)", c["out"])
        execs.append({"step": c["step"],
                      "command": str(c["args"].get("command", ""))[:200],
                      "exit": int(m.group(1)) if m else None,
                      "out": c["out"]})
    shell_error = lambda o: bool(re.search(
        r"syntax error near|command not found", o))
    tests = []
    for e in execs:
        if re.search(r"node --test|npm test|apex-test|sf apex run test", e["command"]):
            p = re.search(r"ℹ pass (\d+)", e["out"])
            f = re.search(r"ℹ fail (\d+)", e["out"])
            tests.append({"step": e["step"], "command": e["command"][:120],
                          "pass": p.group(1) if p else None,
                          "fail": f.group(1) if f else None,
                          "exit": e["exit"]})
    lint = [e for e in execs if re.search(r"lint\.py", e["command"])]
    edits = [c["args"].get("file_path") or c["args"].get("notebook_path") or ""
             for c in calls if c["tool"] in ("edit", "write", "notebook_edit")]
    edits = [p for p in edits if p]
    errors = []
    for e in execs:
        if (e["exit"] is not None and e["exit"] != 0) or shell_error(e["out"]):
            errline = next((l for l in e["out"].splitlines()
                            if re.search(r"(?i)error|fatal|fail|not found", l)),
                           e["out"])
            errors.append({"step": e["step"], "command": e["command"][:120],
                           "exit": e["exit"], "error": first_line(errline)})
    finals = [s for s in steps
              if s.get("source") == "agent" and s.get("message")]
    record = {
        "session_id": data.get("session_id"),
        "model": (data.get("agent") or {}).get("model_name", ""),
        "started": steps[0].get("timestamp", "") if steps else "",
        "ended": steps[-1].get("timestamp", "") if steps else "",
        "totals": {
            "steps": len(steps),
            "tool_calls": len(calls),
            "prompt_tokens": (data.get("final_metrics") or {}).get("total_prompt_tokens"),
            "completion_tokens": (data.get("final_metrics") or {}).get("total_completion_tokens"),
        },
        "tools": [{"tool": t, "count": n} for t, n in
                  Counter(c["tool"] for c in calls).most_common()],
        "skills": sorted({c["args"].get("skill", "") for c in calls
                          if c["tool"] == "skill"} - {""}),
        "files_edited": [{"file": f, "edits": n} for f, n in Counter(edits).most_common()],
        "commands": {
            "total": len(execs),
            "failed": sum(1 for e in execs if e["exit"] not in (None, 0)),
            "shell_errors": sum(1 for e in execs if shell_error(e["out"])),
        },
        "tests": tests,
        "lint": {"calls": len(lint),
                 "failed": sum(1 for e in lint if e["exit"] not in (None, 0))},
        "errors": errors[:25],
        "final_reply": str(finals[-1].get("message", ""))[:2000] if finals else "",
    }
    out_text = json.dumps(record, indent=1)
    if print_only:
        print(out_text)
        return
    out = re.sub(r"\.json$", "", path) + ".record.json"
    with open(out, "w") as out_file:
        out_file.write(out_text + "\n")
    print(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("usage: trace-summary.py <trace.json> [--print-only]")
        sys.exit(2)
    main(args[0], "--print-only" in sys.argv)
