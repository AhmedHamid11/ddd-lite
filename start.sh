#!/usr/bin/env bash
set -euo pipefail

script_dir="$(cd "$(dirname "$0")" && pwd)"
trace_dir="$HOME/Documents/ddd-lite-traces"
mkdir -p "$trace_dir"
trace="$trace_dir/session-$(date +%Y%m%d-%H%M%S).atif.json"

echo "Trace: $trace"
devin \
  --config "$script_dir/clean-config.json" \
  --export "$trace" \
  "$@" || true

[ -f "$trace" ] && python3 "$script_dir/trace-summary.py" "$trace"
