#!/usr/bin/env bash
set -euo pipefail

trace_dir="$HOME/Documents/ddd-lite-traces"
mkdir -p "$trace_dir"
trace="$trace_dir/session-$(date +%Y%m%d-%H%M%S).atif.json"

echo "Trace: $trace"
exec devin \
  --config "$HOME/.config/devin/skills/ddd-lite/clean-config.json" \
  --export "$trace" \
  "$@"
