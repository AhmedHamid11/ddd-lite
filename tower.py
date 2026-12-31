#!/usr/bin/env python3
"""ddd tower (experimental): a dashboard for the flight controller, and the line between it and the terminal.

One server shows every runway under <home>/flights. Each runway keeps its messages in <flight folder>/tower.json.

Usage: tower.py serve [port]
     | listen <flight folder> [more folders ...]
     | say <flight folder> "<answer>" ["<flight name>"]
     | ask <flight folder> "<flight name>" cannot-undo|production|sent-outside|business-rule "<question>" "<recommendation>"
"""
import contextlib
import fcntl
import json
import os
import re
import secrets
import sys
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import flight
import loop

STORE_NAME = "tower.json"
HEARTBEAT_NAME = "tower.listening"
TOKEN_NAME = "tower.token"
PAGE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tower", "index.html")
DEFAULT_PORT = 8791
HEARTBEAT_SECONDS = 6
MESSAGE_LIMIT = 4000
ON_THE_RUNWAY = ("landed", "proven")


class TowerError(Exception):
    pass


def home():
    return os.path.abspath(os.environ.get("DDD_HOME") or os.path.expanduser("~/Documents/ddd"))


def flights_home():
    return os.path.join(home(), "flights")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


@contextlib.contextmanager
def store(folder):
    """The runway's messages, locked for one read-change-write; saved only when changed."""
    with open(os.path.join(folder, STORE_NAME), "a+") as store_file:
        fcntl.flock(store_file, fcntl.LOCK_EX)
        store_file.seek(0)
        raw = store_file.read()
        data = json.loads(raw) if raw.strip() else {"events": [], "snapshot": None, "delivered": 0}
        before = json.dumps(data, sort_keys=True)
        yield data
        if json.dumps(data, sort_keys=True) != before:
            store_file.seek(0)
            store_file.truncate()
            json.dump(data, store_file, indent=1)
            store_file.write("\n")


def add_event(data, kind, text, flight_name=None, **extra):
    event = {"id": len(data["events"]) + 1, "at": now(), "kind": kind, "flight": flight_name, "text": text}
    event.update(extra)
    data["events"].append(event)
    return event


def status_text(state, entry):
    if state == "waiting":
        return f"waiting: {entry['waits']}"
    if state == "built":
        return f"built: {entry['saved'] or 'not saved yet'}"
    if state == "landed":
        return "landed on the runway, not yet checked there"
    if state == "proven":
        return "proven on the runway"
    if state == "stopped":
        return f"stopped: {entry['note'] or 'no reason given'}"
    return "in the air"


def sync_into(data, ledger):
    """Add one status event for each flight whose state changed since the last look."""
    seen = {entry["name"]: [flight.shown_state(entry), entry["waits"]] for entry in ledger["flights"]}
    if data["snapshot"] is None:
        add_event(data, "status", f"dashboard connected: {len(seen)} flights on the board")
    else:
        for entry in ledger["flights"]:
            state = flight.shown_state(entry)
            if data["snapshot"].get(entry["name"]) != seen[entry["name"]]:
                add_event(data, "status", status_text(state, entry), entry["name"], state=state)
    data["snapshot"] = seen


def sync(folder):
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)


def known_flight(ledger, name):
    try:
        return flight.flight_named(ledger, name)["name"]
    except flight.FlightError as error:
        raise TowerError(str(error))


def message_text(text):
    cleaned = (text or "").strip()
    if not cleaned:
        raise TowerError("the message is empty")
    if len(cleaned) > MESSAGE_LIMIT:
        raise TowerError(f"the message is over {MESSAGE_LIMIT} characters")
    return cleaned


def say(folder, text, flight_name=None):
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)
        add_event(data, "tower", message_text(text), known_flight(ledger, flight_name) if flight_name else None)
    return "said on the dashboard"


def ask(folder, flight_name, kind, question, recommended):
    if kind not in loop.SERIOUS_KINDS:
        raise TowerError(f"'{kind}' is not a kind of serious decision: {', '.join(loop.SERIOUS_KINDS)}. "
                         "A question that fits none is not asked: take your recommendation")
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)
        event = add_event(data, "ask", message_text(question), known_flight(ledger, flight_name), ask_kind=kind,
                          recommended=message_text(recommended), open=True, answer=None)
    return f"question {event['id']} is on the dashboard: the answer arrives through listen"


def user_say(folder, text, flight_name=None, answers=None):
    """A message the user wrote in the dashboard; `answers` is the id of the question it settles."""
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)
        cleaned = message_text(text)
        target = known_flight(ledger, flight_name) if flight_name else None
        if answers is not None:
            asked = [event for event in data["events"] if event["id"] == answers and event["kind"] == "ask"]
            if not asked or not asked[0]["open"]:
                raise TowerError(f"question {answers} is not open")
            asked[0]["open"], asked[0]["answer"] = False, cleaned
            target = asked[0]["flight"]
        return add_event(data, "you", cleaned, target, answers=answers)


def touch_heartbeat(folder):
    with open(os.path.join(folder, HEARTBEAT_NAME), "w") as heartbeat_file:
        heartbeat_file.write(now() + "\n")


def is_listening(folder):
    try:
        return time.time() - os.path.getmtime(os.path.join(folder, HEARTBEAT_NAME)) < HEARTBEAT_SECONDS
    except OSError:
        return False


def undelivered(folder):
    """Messages the user wrote that no listener has handed to the terminal yet; marks them handed over."""
    with store(folder) as data:
        fresh = [event for event in data["events"] if event["kind"] == "you" and event["id"] > data["delivered"]]
        if fresh:
            data["delivered"] = fresh[-1]["id"]
        questions = {event["id"]: event["text"] for event in data["events"] if event["kind"] == "ask"}
    return fresh, questions


def delivery_lines(folder, fresh, questions):
    lines = []
    for event in fresh:
        lines.append(f"message from the dashboard ({folder})")
        lines.append(f"  to: flight '{event['flight']}'" if event["flight"] else "  to: the tower (a one-off question)")
        if event.get("answers"):
            lines.append(f"  answers question {event['answers']}: {questions.get(event['answers'], '?')}")
        lines.append(f"  text: {event['text']}")
    lines.append(f"answer on the dashboard: python3 {os.path.abspath(__file__)} say {folder} \"<answer>\" [\"<flight name>\"]")
    lines.append("then start listen again")
    return lines


def listen(*folders, wait_seconds=1, give_up_after=None):
    """Block until the user writes in the dashboard for one of these runways, then print what they wrote."""
    for folder in folders:
        flight.read_ledger(folder)
    started = time.time()
    while True:
        for folder in folders:
            touch_heartbeat(folder)
            fresh, questions = undelivered(folder)
            if fresh:
                return "\n".join(delivery_lines(folder, fresh, questions))
        if give_up_after is not None and time.time() - started > give_up_after:
            raise TowerError("no message from the dashboard yet")
        time.sleep(wait_seconds)


def runway_folders():
    try:
        names = sorted(os.listdir(flights_home()), reverse=True)
    except OSError:
        return []
    return [os.path.join(flights_home(), name) for name in names
            if os.path.exists(flight.ledger_path_in(os.path.join(flights_home(), name)))]


def runway_state(folder):
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)
        events = [dict(event) for event in data["events"]]
    numbers = {entry["name"]: f"F{index}" for index, entry in enumerate(ledger["flights"], start=1)}
    reached = {}
    for event in events:
        event["f"] = numbers.get(event["flight"])
        if event["kind"] == "status" and event.get("state") in ON_THE_RUNWAY:
            reached.setdefault(event["flight"], {})[event["state"]] = event["at"]
    flights = []
    for entry in ledger["flights"]:
        open_questions = sum(1 for event in events
                             if event["kind"] == "ask" and event["open"] and event["flight"] == entry["name"])
        flights.append({"n": numbers[entry["name"]], "name": entry["name"], "ask": entry["ask"],
                        "state": flight.shown_state(entry), "saved": entry["saved"],
                        "note": entry["waits"] or entry["note"], "thread": entry["thread"], "qs": open_questions,
                        "landed_at": reached.get(entry["name"], {}).get("landed"),
                        "proven_at": reached.get(entry["name"], {}).get("proven")})
    return {"folder": os.path.basename(folder), "runway": ledger["runway"], "branch": ledger["branch"],
            "holds": ledger["holds"], "flights": flights, "events": events, "listening": is_listening(folder)}


def all_state():
    runways = []
    for folder in runway_folders():
        try:
            runways.append(runway_state(folder))
        except (flight.FlightError, ValueError, KeyError):
            continue
    return {"runways": runways, "now": now()}


def folder_named(name):
    """A runway folder by its own name only, so a request can never reach outside <home>/flights."""
    folder = os.path.join(flights_home(), os.path.basename(str(name or "")))
    if not os.path.exists(flight.ledger_path_in(folder)):
        raise TowerError(f"no runway named '{name}'")
    return folder


def token():
    path = os.path.join(home(), TOKEN_NAME)
    if not os.path.exists(path):
        os.makedirs(home(), exist_ok=True)
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as token_file:
            token_file.write(secrets.token_urlsafe(24) + "\n")
    with open(path) as token_file:
        return token_file.read().strip()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *arguments):
        pass

    def reply(self, code, body, content_type="application/json"):
        payload = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def allowed(self):
        given = parse_qs(urlparse(self.path).query).get("t", [""])[0]
        return secrets.compare_digest(given, token())

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            with open(PAGE_PATH, "rb") as page_file:
                return self.reply(200, page_file.read(), "text/html; charset=utf-8")
        if path == "/api/state":
            if not self.allowed():
                return self.reply(403, {"error": "open the dashboard with the address serve printed"})
            return self.reply(200, all_state())
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path != "/api/say":
            return self.reply(404, {"error": "not found"})
        if not self.allowed():
            return self.reply(403, {"error": "open the dashboard with the address serve printed"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(min(length, 4 * MESSAGE_LIMIT)) or b"{}")
            event = user_say(folder_named(body.get("folder")), body.get("text"), body.get("flight") or None,
                             body.get("answers"))
        except (TowerError, flight.FlightError, ValueError, AttributeError) as error:
            return self.reply(400, {"error": str(error)})
        self.reply(200, {"id": event["id"]})


def ours_is_running(address):
    try:
        with urllib.request.urlopen(address.replace("/?t=", "/api/state?t="), timeout=2) as answer:
            return "runways" in json.load(answer)
    except (OSError, ValueError):
        return False


def serve(port=DEFAULT_PORT):
    """Serve the dashboard on this machine only; the address carries a key the page needs to read or write."""
    address = f"http://127.0.0.1:{int(port)}/?t={token()}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", int(port)), Handler)
    except OSError:
        if ours_is_running(address):
            return f"a dashboard is already running: {address}"
        raise TowerError(f"port {int(port)} is used by something else: pick another with tower.py serve <port>")
    print(f"ok dashboard at {address}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return "dashboard stopped"


STEPS = {"serve": (serve, 0, 1), "listen": (listen, 1, None), "say": (say, 2, 3), "ask": (ask, 5, 5)}


def main():
    arguments = sys.argv[1:]
    if not arguments or arguments[0] not in STEPS:
        print(__doc__.strip())
        sys.exit(2)
    step, fewest, most = STEPS[arguments[0]]
    given = len(arguments) - 1
    if given < fewest or (most is not None and given > most):
        print(__doc__.strip())
        sys.exit(2)
    try:
        result = step(*arguments[1:])
        print(result if step is listen else f"ok {result}")
    except (TowerError, flight.FlightError) as error:
        print(error)
        sys.exit(1)


if __name__ == "__main__":
    main()
