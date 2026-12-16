#!/usr/bin/env python3
"""ddd live check: runs one headless Devin session in a fresh temp dir and saves the transcript.

Usage: realcheck.py "<prompt>" <out dir> [--minutes N]   (default 20)
"""
import os
import subprocess
import sys
import tempfile


def main():
    arguments = sys.argv[1:]
    minutes = 20
    if "--minutes" in arguments:
        flag = arguments.index("--minutes")
        arguments.pop(flag)
        minutes = float(arguments.pop(flag))
    if len(arguments) != 2:
        print(__doc__.strip())
        sys.exit(2)
    prompt, out_dir = arguments
    os.makedirs(out_dir, exist_ok=True)
    export_path = os.path.join(out_dir, "run.json")
    stdout_path = os.path.join(out_dir, "stdout.txt")
    with tempfile.TemporaryDirectory() as workdir:
        try:
            result = subprocess.run(
                ["devin", "-p", prompt, "--permission-mode", "dangerous",
                 "--respect-workspace-trust", "false", "--export", export_path],
                cwd=workdir, capture_output=True, text=True, timeout=minutes * 60)
        except subprocess.TimeoutExpired:
            with open(stdout_path, "w") as out_file:
                out_file.write("")
            print(f"devin session did not finish in {minutes} minutes")
            sys.exit(1)
    with open(stdout_path, "w") as out_file:
        out_file.write(result.stdout + result.stderr)
    print(stdout_path)
    print(export_path)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
