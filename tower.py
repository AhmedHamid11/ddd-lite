#!/usr/bin/env python3
"""ddd tower (experimental): a dashboard for the flight controller, and the line between it and the terminal.

One server shows every runway under <home>/flights. Each runway keeps its messages in <flight folder>/tower.json.

Usage: tower.py serve [port]
     | listen <flight folder> [more folders ...]
     | say <flight folder> "<answer>" ["<flight name>"]
     | ask <flight folder> "<flight name>" cannot-undo|production|sent-outside|business-rule "<question>" "<recommendation>"
     | show <flight folder> <image file> "<caption>" ["<flight name>"]
     | server add <ssh name> [port] | server remove <ssh name> | server list
"""
import base64
import contextlib
import fcntl
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

import flight
import loop

STORE_NAME = "tower.json"
HEARTBEAT_NAME = "tower.listening"
TOKEN_NAME = "tower.token"
SERVERS_NAME = "tower-servers.json"
SSH_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._@-]*$")
REMOTE_KEY_COMMAND = 'cat "${DDD_HOME:-$HOME/Documents/ddd}/tower.token"'
PAGE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tower", "index.html")
DEFAULT_PORT = 8791
HEARTBEAT_SECONDS = 6
MESSAGE_LIMIT = 4000
FILES_NAME = "tower-files"
IMAGE_LIMIT = 8 * 1024 * 1024
BODY_LIMIT = 12 * 1024 * 1024
IMAGE_TYPES = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
IMAGE_STARTS = {"png": b"\x89PNG", "jpg": b"\xff\xd8", "gif": b"GIF8", "webp": b"RIFF"}
IMAGE_FILE = re.compile(r"^\d+\.(png|jpg|gif|webp)$")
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


def checked_image(kind, content):
    """A picture's file ending and bytes, refused unless it really is a png, jpg, gif or webp of a sane size."""
    kind = {"jpeg": "jpg"}.get(kind.lower(), kind.lower())
    if kind not in IMAGE_TYPES or not content.startswith(IMAGE_STARTS[kind]):
        raise TowerError("the picture must be a png, jpg, gif or webp file")
    if len(content) > IMAGE_LIMIT:
        raise TowerError("the picture is over 8 MB")
    return kind, content


def image_from_page(data_url):
    if not data_url:
        return None
    found = re.match(r"^data:image/(png|jpeg|jpg|gif|webp);base64,(.+)$", str(data_url), re.S)
    if not found:
        raise TowerError("the picture must be a png, jpg, gif or webp file")
    try:
        return checked_image(found.group(1), base64.b64decode(found.group(2), validate=True))
    except ValueError:
        raise TowerError("the picture did not arrive whole: attach it again")


def image_from_file(path):
    try:
        with open(path, "rb") as image_file:
            return checked_image(os.path.splitext(path)[1].lstrip("."), image_file.read(IMAGE_LIMIT + 1))
    except OSError:
        raise TowerError(f"cannot read the picture {path}")


def keep_image(folder, event, picture):
    """Save a message's picture beside the runway's messages, named after the message."""
    if picture is None:
        return
    kind, content = picture
    os.makedirs(os.path.join(folder, FILES_NAME), exist_ok=True)
    event["image"] = f"{event['id']}.{kind}"
    with open(os.path.join(folder, FILES_NAME, event["image"]), "wb") as image_file:
        image_file.write(content)


def image_path(folder, name):
    if not IMAGE_FILE.match(str(name or "")):
        raise TowerError("no such picture")
    path = os.path.join(folder, FILES_NAME, name)
    if not os.path.exists(path):
        raise TowerError("no such picture")
    return path


def show(folder, image_file, caption, flight_name=None):
    """Put a picture from the terminal side into the dashboard's chat."""
    picture = image_from_file(image_file)
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)
        event = add_event(data, "tower", message_text(caption), known_flight(ledger, flight_name) if flight_name else None)
        keep_image(folder, event, picture)
    return "picture shown on the dashboard"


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


def user_say(folder, text, flight_name=None, answers=None, image=None):
    """A message the user wrote in the dashboard; `answers` is the id of the question it settles."""
    picture = image_from_page(image)
    ledger = flight.read_ledger(folder)
    with store(folder) as data:
        sync_into(data, ledger)
        cleaned = "(picture)" if picture and not str(text or "").strip() else message_text(text)
        target = known_flight(ledger, flight_name) if flight_name else None
        if answers is not None:
            asked = [event for event in data["events"] if event["id"] == answers and event["kind"] == "ask"]
            if not asked or not asked[0]["open"]:
                raise TowerError(f"question {answers} is not open")
            asked[0]["open"], asked[0]["answer"] = False, cleaned
            target = asked[0]["flight"]
        event = add_event(data, "you", cleaned, target, answers=answers)
        keep_image(folder, event, picture)
        return event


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
        if event.get("image"):
            lines.append(f"  picture: {os.path.abspath(os.path.join(folder, FILES_NAME, event['image']))} (open it and look)")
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
        delivered = data["delivered"]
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
            "holds": ledger["holds"], "flights": flights, "events": events, "listening": is_listening(folder),
            "delivered": delivered}


def local_state():
    runways = []
    for folder in runway_folders():
        try:
            runways.append(dict(runway_state(folder), server=""))
        except (flight.FlightError, ValueError, KeyError):
            continue
    return runways


def read_servers():
    """The other machines whose runways this dashboard also shows, each reached by its ssh name."""
    try:
        with open(os.path.join(home(), SERVERS_NAME)) as servers_file:
            return json.load(servers_file)
    except (OSError, ValueError):
        return []


def write_servers(servers):
    os.makedirs(home(), exist_ok=True)
    with open(os.path.join(home(), SERVERS_NAME), "w") as servers_file:
        json.dump(servers, servers_file, indent=1)
        servers_file.write("\n")


def add_server(host, port=DEFAULT_PORT):
    host = str(host or "").strip()
    if not SSH_NAME.match(host):
        raise TowerError("give the server's ssh name, the word you type after `ssh`: letters, digits, dots, dashes, @")
    if not str(port).isdigit() or not 1 <= int(port) <= 65535:
        raise TowerError("the port is a number from 1 to 65535")
    servers = [server for server in read_servers() if server["host"] != host]
    write_servers(servers + [{"host": host, "port": int(port)}])
    return f"{host} added: its runways show on the dashboard once tower.py serve runs there"


def remove_server(host):
    servers = read_servers()
    if not any(server["host"] == host for server in servers):
        raise TowerError(f"no server named '{host}'")
    write_servers([server for server in servers if server["host"] != host])
    return f"{host} removed"


def list_servers():
    return "; ".join(f"{server['host']} (port {server['port']})" for server in read_servers()) or "no servers added"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Remote:
    """One other machine: an ssh tunnel to the dashboard running there, and the last state read through it."""

    def __init__(self, host, port):
        self.host, self.port = host, port
        self.tunnel, self.local_port, self.key = None, None, ""
        self.runways, self.problem, self.closed = [], "connecting", False
        threading.Thread(target=self.keep_fresh, daemon=True).start()

    def keep_fresh(self):
        while not self.closed:
            try:
                self.runways = self.request("/api/state")["runways"]
                self.problem = ""
            except TowerError as error:
                self.runways, self.problem = [], str(error)
            time.sleep(2)

    def connect(self):
        if self.tunnel is not None and self.tunnel.poll() is None:
            return
        options = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
        try:
            asked = subprocess.run(options + [self.host, REMOTE_KEY_COMMAND], capture_output=True, text=True, timeout=25)
        except (OSError, subprocess.TimeoutExpired):
            raise TowerError(f"cannot reach {self.host} over ssh")
        if asked.returncode != 0 or not asked.stdout.strip():
            reason = (asked.stderr.strip().splitlines() or ["no dashboard has run there yet"])[-1]
            raise TowerError(f"cannot read the dashboard key on {self.host}: {reason}")
        self.key, self.local_port = asked.stdout.strip(), free_port()
        self.tunnel = subprocess.Popen(
            options + ["-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=15", "-N", "-L",
                       f"127.0.0.1:{self.local_port}:127.0.0.1:{self.port}", self.host],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(1.5)

    def request(self, path, body=None):
        self.connect()
        payload = None if body is None else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(
                    f"http://127.0.0.1:{self.local_port}{path}?t={self.key}", data=payload), timeout=6) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as error:
            try:
                raise TowerError(json.load(error).get("error") or f"{self.host} refused the request")
            except ValueError:
                raise TowerError(f"{self.host} refused the request")
        except (OSError, ValueError):
            raise TowerError(f"the dashboard is not running on {self.host}: start it there with tower.py serve")

    def say(self, body):
        return self.request("/api/say", body)

    def picture(self, folder, name):
        self.connect()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.local_port}/api/file?t={self.key}"
                                        f"&folder={quote(folder)}&name={quote(name)}", timeout=15) as answer:
                return answer.read(), answer.headers.get_content_type()
        except OSError:
            raise TowerError("no such picture")

    def close(self):
        self.closed = True
        if self.tunnel is not None and self.tunnel.poll() is None:
            self.tunnel.terminate()


REMOTES = {}
REMOTES_LOCK = threading.Lock()


def remotes(make=Remote):
    """One live Remote for each server on the list; a removed server's tunnel is closed."""
    with REMOTES_LOCK:
        wanted = {server["host"]: server["port"] for server in read_servers()}
        for host in [host for host, remote in REMOTES.items() if wanted.get(host) != remote.port]:
            REMOTES.pop(host).close()
        for host, port in wanted.items():
            if host not in REMOTES:
                REMOTES[host] = make(host, port)
        return dict(REMOTES)


def all_state():
    runways, servers = local_state(), []
    for host, remote in remotes().items():
        theirs = [dict(runway, folder=f"{host}:{runway['folder']}", server=host) for runway in remote.runways
                  if not runway.get("server")]
        runways += theirs
        servers.append({"host": host, "port": remote.port, "problem": remote.problem, "runways": len(theirs)})
    return {"runways": runways, "servers": servers, "now": now()}


def say_from_page(body):
    """A message from the page: to a runway on this machine, or passed on to the server that holds it."""
    name = str(body.get("folder") or "")
    if ":" in name:
        host, their_folder = name.split(":", 1)
        remote = remotes().get(host)
        if remote is None:
            raise TowerError(f"no server named '{host}'")
        return remote.say(dict(body, folder=their_folder))["id"]
    return user_say(folder_named(name), body.get("text"), body.get("flight") or None, body.get("answers"),
                    body.get("image"))["id"]


def picture_for_page(folder_name, name):
    """A chat picture's bytes and type, from this machine or from the server that holds the runway."""
    if ":" in folder_name:
        host, their_folder = folder_name.split(":", 1)
        remote = remotes().get(host)
        if remote is None:
            raise TowerError(f"no server named '{host}'")
        content, content_type = remote.picture(their_folder, name)
        if content_type not in IMAGE_TYPES.values():
            raise TowerError("no such picture")
        return content, content_type
    path = image_path(folder_named(folder_name), name)
    with open(path, "rb") as image_file:
        return image_file.read(), IMAGE_TYPES[name.rsplit(".", 1)[1]]


def change_servers(body):
    if body.get("add"):
        return add_server(body["add"], body.get("port") or DEFAULT_PORT)
    if body.get("remove"):
        return remove_server(body["remove"])
    raise TowerError("say which server to add or remove")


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
        self.send_header("X-Content-Type-Options", "nosniff")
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
        if path == "/api/file":
            if not self.allowed():
                return self.reply(403, {"error": "open the dashboard with the address serve printed"})
            asked = parse_qs(urlparse(self.path).query)
            try:
                content, content_type = picture_for_page(asked.get("folder", [""])[0], asked.get("name", [""])[0])
            except TowerError as error:
                return self.reply(404, {"error": str(error)})
            return self.reply(200, content, content_type)
        self.reply(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/say", "/api/servers"):
            return self.reply(404, {"error": "not found"})
        if not self.allowed():
            return self.reply(403, {"error": "open the dashboard with the address serve printed"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length > BODY_LIMIT:
                return self.reply(400, {"error": "the message is too large: a picture can be at most 8 MB"})
            body = json.loads(self.rfile.read(length) or b"{}")
            if path == "/api/servers":
                return self.reply(200, {"ok": change_servers(body)})
            answer = {"id": say_from_page(body)}
        except (TowerError, flight.FlightError, ValueError, AttributeError) as error:
            return self.reply(400, {"error": str(error)})
        self.reply(200, answer)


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


def server(action, *rest):
    actions = {"add": (add_server, 1, 2), "remove": (remove_server, 1, 1), "list": (list_servers, 0, 0)}
    if action not in actions or not actions[action][1] <= len(rest) <= actions[action][2]:
        raise TowerError("server add <ssh name> [port] | server remove <ssh name> | server list")
    return actions[action][0](*rest)


STEPS = {"serve": (serve, 0, 1), "listen": (listen, 1, None), "say": (say, 2, 3), "show": (show, 3, 4), "ask": (ask, 5, 5),
         "server": (server, 1, 3)}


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
