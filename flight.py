#!/usr/bin/env python3
"""ddd flight ledger: records each ask a flight controller hands out in <flight folder>/flight.json and refuses a step out of order.

Usage: flight.py open <folder> "<runway>" "<landing branch>" "<what the runway holds now>"
     | takeoff <folder> "<flight name>" "<the ask, in the user's words>" [touched path ...]
     | wait <folder> "<flight name>" "<what it waits for>" | go <folder> "<flight name>"
     | built <folder> "<flight name>" <thread folder> "<PR link, or none: why>"
     | land <folder> "<flight name>" | prove <folder> "<flight name>"
     | stop <folder> "<flight name>" "<why>" | board <folder> | status <folder>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import loop
import x

LEDGER_NAME = "flight.json"
BOARD_NAME = "board.json"
PAGE_NAME = "x.html"
LINE_LIMIT = 160
IN_THE_AIR = ("building", "built")
ON_THE_RUNWAY = ("landed", "proven")
FINISHED = ("proven", "stopped")
WORKER_MODEL = ("worker model: lower than your own. Opus by default, Haiku for a small mechanical ask. "
                "Never your own model.")


class FlightError(Exception):
    pass


def ledger_path_in(folder):
    return os.path.join(folder, LEDGER_NAME)


def board_path_in(folder):
    return os.path.join(folder, BOARD_NAME)


def read_ledger(folder):
    if not os.path.exists(ledger_path_in(folder)):
        raise FlightError(f"no {LEDGER_NAME} in {folder}: begin with flight.py open")
    try:
        with open(ledger_path_in(folder)) as ledger_file:
            return json.load(ledger_file)
    except ValueError:
        raise FlightError(f"{LEDGER_NAME} in {folder} is not readable: it is written only by flight.py")


def write_ledger(folder, ledger):
    with open(ledger_path_in(folder), "w") as ledger_file:
        json.dump(ledger, ledger_file, indent=1)
        ledger_file.write("\n")


def write_changed_ledger(folder, ledger):
    ledger["changes"] += 1
    write_ledger(folder, ledger)


def one_line(text, what):
    cleaned = text.strip()
    if not cleaned:
        raise FlightError(f"{what} is empty: say it in one line")
    if "\n" in cleaned or len(cleaned) > LINE_LIMIT:
        raise FlightError(f"{what} must be one line of at most {LINE_LIMIT} characters")
    return cleaned


def plain_line(text, what):
    """One line that also passes the plain-language check the proof page uses."""
    cleaned = one_line(text, what)
    problems = x.plain_language_problems_in([(what, cleaned)])
    if problems:
        raise FlightError("say it more plainly:\n  " + "\n  ".join(problems))
    return cleaned


def flight_named(ledger, name):
    for flight in ledger["flights"]:
        if flight["name"] == name.strip():
            return flight
    known = ", ".join(f"'{flight['name']}'" for flight in ledger["flights"]) or "none yet"
    raise FlightError(f"no flight named '{name.strip()}': the flights are {known}")


def flight_in_state(ledger, name, wanted, next_step):
    flight = flight_named(ledger, name)
    if flight["state"] != wanted:
        raise FlightError(f"'{flight['name']}' is at '{flight['state']}', not '{wanted}': {next_step}")
    if flight["waits"]:
        raise FlightError(f"'{flight['name']}' waits for: {flight['waits']}. Settle it, then run go")
    return flight


def open_runway(folder, runway, branch, holds):
    if os.path.exists(ledger_path_in(folder)):
        raise FlightError(f"a runway is already open in {folder}")
    ledger = {"runway": one_line(runway, "the runway"), "branch": one_line(branch, "the landing branch"),
              "holds": one_line(holds, "what the runway holds now"), "flights": [], "changes": 0, "board": None}
    os.makedirs(folder, exist_ok=True)
    write_ledger(folder, ledger)
    return "runway open: save the landing branch to the remote, then take off one flight for each ask"


def paths_overlap(first, second):
    return first == second or first.startswith(second.rstrip("/") + "/") or second.startswith(first.rstrip("/") + "/")


def neighbours_of(ledger, touches):
    neighbours = []
    for flight in ledger["flights"]:
        if flight["state"] not in IN_THE_AIR:
            continue
        shared = sorted({theirs for theirs in flight["touches"] for ours in touches if paths_overlap(ours, theirs)})
        if shared:
            neighbours.append((flight, shared))
    return neighbours


def brief(ledger, name, ask, neighbours):
    runway, branch = ledger["runway"], ledger["branch"]
    if neighbours:
        nearby = "; ".join(f"'{flight['name']}' is changing {', '.join(shared)}" for flight, shared in neighbours)
    else:
        nearby = "no other flight in the air names your files"
    return "\n".join([
        f"Brief for '{name}'. Paste it to the worker unchanged, above anything you add.",
        "",
        "You are one worker under a flight controller. Run this ask with the ddd loop (`/ddd:loop`). "
        "Where this brief and the loop differ, the brief wins.",
        f"The ask, in the user's words: \"{ask}\"",
        f"Where to work: your own worktree, on a new branch from `{branch}`. That branch is what {runway} holds now. "
        "Never work in the controller's folder.",
        f"Neighbours: {nearby}. Stay inside the part your ask names. No reformatting. "
        "Change a shared file only by adding to it, and name it in your report.",
        f"Limits: never write to {runway} or to production, code or data. Never merge or close anyone's PR. "
        "Read-only checks are fine.",
        "Decisions: you cannot reach the user. Decide what is safe. For a serious decision (rule 5), "
        "stop and report the question with your recommendation.",
        f"First stop, at built: commit, save your branch to the remote, and open one PR for each atom into `{branch}`. "
        "Then report: thread folder, branch and commit, PR links, files changed, what to land and how, "
        f"decisions made, and the steps to check it on {runway}. Do not verify yet.",
        f"Second leg, after the controller says it has landed: verify on {runway} through the real user path, "
        "record it, build the proof page, and report your `ready` record.",
    ])


def takeoff(folder, name, ask, *touches):
    ledger = read_ledger(folder)
    flight_name = one_line(name, "the flight name")
    if any(flight["name"] == flight_name for flight in ledger["flights"]):
        raise FlightError(f"a flight named '{flight_name}' already exists: pick another name")
    if not ask.strip():
        raise FlightError("give the ask in the user's own words")
    named_paths = [path.strip() for path in touches if path.strip()]
    neighbours = neighbours_of(ledger, named_paths)
    ledger["flights"].append({"name": flight_name, "ask": ask.strip(), "touches": named_paths, "state": "building",
                              "waits": "", "thread": "", "saved": "", "note": "", "shown_at_change": None})
    write_changed_ledger(folder, ledger)
    warnings = [f"shares {', '.join(shared)} with '{flight['name']}' ({flight['state']}): "
                "give both to one worker as stacked atoms, or land that one first"
                for flight, shared in neighbours]
    warnings.append(WORKER_MODEL)
    return "\n".join([f"'{flight_name}' is in the air"] + warnings + ["", brief(ledger, flight_name, ask.strip(), neighbours)])


def wait(folder, name, reason):
    ledger = read_ledger(folder)
    flight = flight_named(ledger, name)
    if flight["state"] in FINISHED:
        raise FlightError(f"'{flight['name']}' is {flight['state']}: it has nothing to wait for")
    flight["waits"] = plain_line(reason, "what it waits for")
    write_changed_ledger(folder, ledger)
    return f"'{flight['name']}' waits: put the question on the board"


def go(folder, name):
    ledger = read_ledger(folder)
    flight = flight_named(ledger, name)
    if not flight["waits"]:
        raise FlightError(f"'{flight['name']}' is not waiting")
    flight["waits"] = ""
    write_changed_ledger(folder, ledger)
    return f"'{flight['name']}' is back at '{flight['state']}': give the worker the user's call in the user's words"


def loop_state(thread):
    try:
        return loop.read_ledger(thread)["state"]
    except loop.LoopError:
        raise FlightError(f"no loop ledger in {thread}: the worker runs the ddd loop and reports its thread folder")


def built(folder, name, thread, saved):
    ledger = read_ledger(folder)
    flight = flight_in_state(ledger, name, "building", "only a flight that is building can report built")
    thread_folder = os.path.abspath(thread)
    if loop_state(thread_folder) == "planning":
        raise FlightError(f"the loop in {thread_folder} is still planning: the worker builds before it reports")
    where_saved = one_line(saved, "where the code is saved")
    if not where_saved.startswith(("http://", "https://", "none: ")):
        raise FlightError("say where the code is saved: a PR link, or 'none: <why>'")
    flight.update(state="built", thread=thread_folder, saved=where_saved)
    write_changed_ledger(folder, ledger)
    return f"'{flight['name']}' is built: land it when the runway is free, one flight at a time"


def land(folder, name):
    ledger = read_ledger(folder)
    flight = flight_in_state(ledger, name, "built", "a flight lands after its worker reports built")
    earlier = [other["name"] for other in ledger["flights"] if other["state"] in ON_THE_RUNWAY]
    flight["state"] = "landed"
    write_changed_ledger(folder, ledger)
    still_there = ("check these earlier landings are still on the runway: " + ", ".join(f"'{other}'" for other in earlier)
                   if earlier else "this is the first landing")
    return (f"'{flight['name']}' has landed; {still_there}. Save the landing branch to the remote, "
            "then send the worker back in to verify")


def prove(folder, name):
    ledger = read_ledger(folder)
    flight = flight_in_state(ledger, name, "landed", "a flight is proven after it lands")
    state = loop_state(flight["thread"])
    if state != "verified":
        raise FlightError(f"the loop in {flight['thread']} is at '{state}', not verified: "
                          "send the worker back in to verify on the runway")
    if not os.path.exists(os.path.join(flight["thread"], PAGE_NAME)):
        raise FlightError(f"no {PAGE_NAME} in {flight['thread']}: the worker builds the proof page")
    flight["state"] = "proven"
    write_changed_ledger(folder, ledger)
    return f"'{flight['name']}' is proven: open its page and look at every picture before the board says so"


def stop(folder, name, reason):
    ledger = read_ledger(folder)
    flight = flight_named(ledger, name)
    if flight["state"] in FINISHED:
        raise FlightError(f"'{flight['name']}' is already {flight['state']}")
    was_on_runway = flight["state"] == "landed"
    flight.update(state="stopped", waits="", note=plain_line(reason, "why it stopped"))
    write_changed_ledger(folder, ledger)
    return (f"'{flight['name']}' is stopped; it had landed, so take it back off the runway" if was_on_runway
            else f"'{flight['name']}' is stopped")


def shown_state(flight):
    return "waiting" if flight["waits"] else flight["state"]


def reported_earlier(flight, ledger):
    return flight["shown_at_change"] is not None and flight["shown_at_change"] < ledger["changes"]


def board_rows(ledger):
    return [{"flight": flight["name"], "state": shown_state(flight),
             "saved": flight["saved"] or "not saved yet", "note": flight["waits"] or flight["note"]}
            for flight in ledger["flights"] if not reported_earlier(flight, ledger)]


def earlier_line(ledger):
    earlier = [flight["state"] for flight in ledger["flights"] if reported_earlier(flight, ledger)]
    if not earlier:
        return "none"
    return f"{earlier.count('proven')} proven and {earlier.count('stopped')} stopped, shown on an earlier board"


def board(folder):
    ledger = read_ledger(folder)
    rows, earlier = board_rows(ledger), earlier_line(ledger)
    for flight in ledger["flights"]:
        if flight["state"] in FINISHED and flight["shown_at_change"] is None:
            flight["shown_at_change"] = ledger["changes"]
    ledger["board"] = {"changes": ledger["changes"], "flights": rows, "earlier": earlier}
    write_ledger(folder, ledger)
    record = {"mode": "flight-controller", "status": "board",
              "runway": f"{ledger['runway']}, from branch {ledger['branch']}", "preflight": ledger["holds"],
              "flights": rows, "earlier": earlier, "unchecked": [], "questions": [],
              "ledger": os.path.abspath(ledger_path_in(folder))}
    with open(board_path_in(folder), "w") as board_file:
        json.dump(record, board_file, indent=1)
        board_file.write("\n")
    return (f"board written to {os.path.abspath(board_path_in(folder))}: add what is unchecked and any questions, "
            "then render it")


def status(folder):
    ledger = read_ledger(folder)
    lines = [f"{ledger['runway']}, from branch {ledger['branch']}; at open it held: {ledger['holds']}"]
    for flight in ledger["flights"]:
        detail = flight["waits"] or flight["note"] or flight["saved"] or flight["ask"]
        lines.append(f"{shown_state(flight)}: '{flight['name']}': {detail}")
    return "\n".join(lines)


def board_errors(reply):
    folder = os.path.dirname(os.path.abspath(reply["ledger"]))
    try:
        ledger = read_ledger(folder)
    except FlightError:
        return [f"no {LEDGER_NAME} at the board's ledger path: run the flights through flight.py"]
    written = ledger.get("board")
    if not written or written["changes"] != ledger["changes"]:
        return ["the ledger changed since this board was written: run flight.py board again"]
    errors = []
    if reply["flights"] != written["flights"]:
        errors.append("the board's flights differ from the ledger: start from the board.json that flight.py board wrote")
    if reply["earlier"] != written["earlier"]:
        errors.append("the board's earlier line differs from the ledger: keep the one flight.py board wrote")
    return errors + x.plain_language_problems_in(board_words(reply))


def board_words(reply):
    """Every line on the board the controller wrote itself, with where it sits."""
    words = [(f"unchecked[{index}]", line) for index, line in enumerate(reply["unchecked"])]
    for index, item in enumerate(reply["questions"]):
        words += [(f"questions[{index}].question", item["question"]),
                  (f"questions[{index}].recommended", item["recommended"])]
    return words


STEPS = {"open": (open_runway, 4, 4), "takeoff": (takeoff, 3, None), "wait": (wait, 3, 3), "go": (go, 2, 2),
         "built": (built, 4, 4), "land": (land, 2, 2), "prove": (prove, 2, 2), "stop": (stop, 3, 3),
         "board": (board, 1, 1), "status": (status, 1, 1)}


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
        print(f"ok {step(*arguments[1:])}")
    except FlightError as error:
        print(error)
        sys.exit(1)
    note_for_dashboard(arguments[1])


def note_for_dashboard(folder):
    """In ui mode (the folder has a tower.json), add each state change to the dashboard's history as it happens."""
    try:
        import tower
        if os.path.exists(os.path.join(folder, tower.STORE_NAME)):
            tower.sync(folder)
    except Exception:
        pass


if __name__ == "__main__":
    main()
