#!/usr/bin/env python3
"""ddd keep-going hook: remembers each session's loop ledger and sends an unfinished loop back to work.

Usage: keepgoing.py record | stop        (hook JSON on stdin; always exits 0)
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learning
import lint
import render
import x


def sessions_dir():
    if os.environ.get("PLUGIN_DATA"):
        return os.path.join(os.environ["PLUGIN_DATA"], "sessions")
    return os.path.join(learning.home(), ".sessions")


def record(payload):
    response = payload.get("tool_response") or {}
    output = response.get("output") or response.get("stdout") or ""
    hits = re.findall(r"^ledger (.+loop\.json)\s*$", output, re.MULTILINE)
    session = re.sub(r"[^A-Za-z0-9_-]", "_", payload.get("session_id") or "")
    if not hits or not session:
        return
    os.makedirs(sessions_dir(), exist_ok=True)
    with open(os.path.join(sessions_dir(), session), "w") as session_file:
        json.dump({"ledger": hits[-1], "prompt_id": payload.get("prompt_id")}, session_file)


def session_ledger(session_path):
    try:
        with open(session_path) as session_file:
            stored = json.load(session_file)
    except ValueError:
        with open(session_path) as session_file:
            return session_file.read().strip(), None
    return stored.get("ledger"), stored.get("prompt_id")


def squash(text):
    """Text with table padding, separator rows, markup and spacing removed, so only the words are compared."""
    lines = [line for line in (text or "").splitlines() if re.search(r"[^\s|:\-+─│┌┐└┘├┤┬┴┼]", line)]
    return re.sub(r"[\s|*`]+", " ", " ".join(lines)).strip()


def last_record(message):
    for path in reversed(re.findall(rf"^{re.escape(render.FOOTER_PREFIX)}(.+?)\s*$", message or "", re.MULTILINE)):
        try:
            reply = render.load_record(path)
        except (OSError, ValueError):
            continue
        if isinstance(reply, dict) and "mode" in reply and "status" in reply:
            return path, reply
    return None, None


def ends_with_record(message):
    _, reply = last_record(message)
    return reply is not None


def record_lint_errors(message):
    path, reply = last_record(message)
    if reply is None:
        return []
    errors = []
    if not (message or "").rstrip().endswith(render.footer(path)):
        errors.append("nothing may come after the ddd-record line")
    if squash(render.render(reply)) not in squash(message):
        errors.append("the reply does not match its record: paste render.py's output unchanged. "
                      "The user already saw your last reply, so send ONLY the render.py output and its "
                      "ddd-record line, with no other text")
    if reply.get("status") != "questioning":
        errors += lint.reply_errors(json.dumps(reply), no_paths=False)
    return errors


def missing_picture(message, cwd):
    """With PNG mode on, a reply that names a proof page must link a picture that exists."""
    _, reply = last_record(message)
    if reply is None or not str(reply.get("page", "")).endswith(".html") or not x.png_mode():
        return False
    links = re.findall(r"\]\(<?([^)>]+\.png)>?\)", message)
    return not any(os.path.isfile(os.path.join(cwd or os.getcwd(), os.path.expanduser(link))) for link in links)


def stop(payload):
    if payload.get("stop_hook_active"):
        return
    lint_errors = record_lint_errors(payload.get("last_assistant_message"))
    if lint_errors:
        print(json.dumps({"decision": "block", "reason":
                          "ddd reply failed lint: " + "; ".join(lint_errors)}))
        return
    if missing_picture(payload.get("last_assistant_message"), payload.get("cwd")):
        print(json.dumps({"decision": "block", "reason":
                          "ddd PNG mode is on: run x.py on the page, then send the reply again with a clickable "
                          "markdown link to its .png above the record. If x.py prints 'png skipped', say why."}))
        return
    session = re.sub(r"[^A-Za-z0-9_-]", "_", payload.get("session_id") or "")
    session_path = os.path.join(sessions_dir(), session)
    if not session or not os.path.exists(session_path):
        return
    ledger_path, stored_prompt = session_ledger(session_path)
    if not ledger_path or stored_prompt != payload.get("prompt_id"):
        return
    try:
        with open(ledger_path) as ledger_file:
            state = json.load(ledger_file)["state"]
    except (OSError, ValueError, KeyError):
        return
    if state == "verified" or ends_with_record(payload.get("last_assistant_message")):
        return
    print(json.dumps({"decision": "block", "reason":
                      f"ddd loop at '{state}' (ledger {ledger_path}): you ended the turn without a ddd "
                      "record, and nothing waits on the user. Keep going with the next loop step. "
                      "A one-line status update is fine; end the turn only with a ready, blocked, "
                      "or questioning record, or a plain answer to a user question."}))


def main():
    payload = json.load(sys.stdin)
    if not isinstance(payload, dict) or len(sys.argv) != 2:
        return
    if sys.argv[1] == "record":
        record(payload)
    elif sys.argv[1] == "stop":
        stop(payload)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
