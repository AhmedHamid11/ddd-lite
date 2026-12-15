#!/usr/bin/env python3
"""ddd loop ledger: records each loop step in <thread folder>/loop.json and refuses a step out of order.

Usage: loop.py start <folder> yes|no "<why a grill is or is not needed>"
     | question <folder> "<question>" "<recommendation>"
     | answer <folder> <number> safe|serious "<what the ripple found>"
     | decide <folder> <number> "<the user's call>"
     | ripple <folder> | build <folder> | verify <folder> pass|fail|drift | status <folder>
"""
import hashlib
import json
import os
import re
import sys

LEDGER_NAME = "loop.json"
SPEC_NAME = "spec.md"
IMPACT_ORDER = {"high": 0, "low": 1}


class LoopError(Exception):
    pass


def spec_sections(spec_path):
    sections = {}
    current = None
    for line in open(spec_path).read().splitlines():
        heading = re.match(r"^## (.+?)\s*$", line)
        if heading:
            current = heading.group(1).lower()
            sections[current] = []
        elif current is not None and line.strip():
            sections[current].append(line.strip())
    return sections


def done_lines(sections):
    return [line for line in sections.get("done looks like", []) if line.startswith("- ")]


def atom_lines(sections):
    return [line for line in sections.get("atoms", []) if line.startswith("- ")]


def ripple_lines(sections):
    return [line for line in sections.get("ripples", []) if line.lower() != "none"]


def spec_errors(spec_path):
    sections = spec_sections(spec_path)
    errors = []
    if not sections.get("outcome"):
        errors.append("missing '## Outcome' with at least one line: say what the user gets")
    if not done_lines(sections):
        errors.append("missing '## Done looks like' with at least one '- ' line: say how to tell it is done")
    if not atom_lines(sections):
        errors.append("missing '## Atoms' with at least one '- ' line: break the change into its smallest parts")
    if not sections.get("ripples"):
        errors.append("missing '## Ripples': list what else this touches, or write 'None'")
    for line in ripple_lines(sections):
        if not re.match(r"^- (high|low) \| .+ \| .+$", line):
            errors.append(f"bad ripple line, want '- high|low | what it touches | fix': {line[:71]}")
    return errors


def spec_path_in(folder):
    return os.path.join(folder, SPEC_NAME)


def spec_hash(folder):
    return hashlib.sha256(open(spec_path_in(folder), "rb").read()).hexdigest()


def ledger_path_in(folder):
    return os.path.join(folder, LEDGER_NAME)


def read_ledger(folder):
    if not os.path.exists(ledger_path_in(folder)):
        raise LoopError(f"no {LEDGER_NAME} in {folder}: begin with loop.py start")
    try:
        with open(ledger_path_in(folder)) as ledger_file:
            return json.load(ledger_file)
    except ValueError:
        raise LoopError(f"{LEDGER_NAME} in {folder} is not readable: it is written only by loop.py")


def write_ledger(folder, ledger):
    with open(ledger_path_in(folder), "w") as ledger_file:
        json.dump(ledger, ledger_file, indent=1)
        ledger_file.write("\n")


def start(folder, grill_needed, reason):
    if grill_needed not in ("yes", "no"):
        raise LoopError("say yes or no: is a grill needed?")
    if not reason.strip():
        raise LoopError("say why a grill is or is not needed")
    if os.path.exists(ledger_path_in(folder)):
        raise LoopError(f"a loop is already recorded in {folder}")
    os.makedirs(folder, exist_ok=True)
    write_ledger(folder, {"grill_needed": grill_needed == "yes", "grill_reason": reason, "questions": [],
                          "rounds": [], "seen_ripples": [], "rounds_at_drift": None, "state": "planning"})
    return "grill: record each question" if grill_needed == "yes" else "no grill: write the spec, then ripple"


def question_numbered(ledger, number):
    if not number.isdigit() or not 1 <= int(number) <= len(ledger["questions"]):
        raise LoopError(f"no question {number}: there are {len(ledger['questions'])}")
    return ledger["questions"][int(number) - 1]


def question(folder, text, recommendation):
    ledger = read_ledger(folder)
    if not text.strip() or not recommendation.strip():
        raise LoopError("a question needs its text and your recommendation")
    ledger["questions"].append({"question": text, "recommendation": recommendation,
                                "verdict": None, "ripple_found": None, "user_call": None})
    write_ledger(folder, ledger)
    return f"question {len(ledger['questions'])}: ripple the recommendation, then record the answer"


def answer(folder, number, verdict, ripple_found):
    ledger = read_ledger(folder)
    asked = question_numbered(ledger, number)
    if verdict not in ("safe", "serious"):
        raise LoopError("verdict is safe or serious")
    if not ripple_found.strip():
        raise LoopError("say what the ripple found")
    asked["verdict"] = verdict
    asked["ripple_found"] = ripple_found
    write_ledger(folder, ledger)
    return "adopted" if verdict == "safe" else "serious: ask the user, then record their call with decide"


def decide(folder, number, user_call):
    ledger = read_ledger(folder)
    asked = question_numbered(ledger, number)
    if asked["verdict"] != "serious":
        raise LoopError(f"question {number} is not marked serious; only serious ones go to the user")
    if not user_call.strip():
        raise LoopError("record what the user decided")
    asked["user_call"] = user_call
    write_ledger(folder, ledger)
    return "recorded"


def unsettled_question_errors(ledger):
    errors = []
    if ledger["grill_needed"] and not ledger["questions"]:
        errors.append("a grill was needed but no question is recorded")
    for number, asked in enumerate(ledger["questions"], start=1):
        if asked["verdict"] is None:
            errors.append(f"question {number} has no ripple verdict: record it with answer")
        elif asked["verdict"] == "serious" and not asked["user_call"]:
            errors.append(f"question {number} is serious and has no call from the user: record it with decide")
    return errors


def ripple(folder):
    ledger = read_ledger(folder)
    if ledger["state"] not in ("planning", "drifted"):
        raise LoopError(f"the loop is at '{ledger['state']}': run verify before another ripple")
    if not os.path.exists(spec_path_in(folder)):
        raise LoopError(f"no {SPEC_NAME} in {folder}: write the spec first")
    errors = unsettled_question_errors(ledger) + spec_errors(spec_path_in(folder))
    if errors:
        raise LoopError("\n".join(errors))
    new_hits = [line for line in ripple_lines(spec_sections(spec_path_in(folder)))
                if line not in ledger["seen_ripples"]]
    ledger["seen_ripples"] += new_hits
    ledger["rounds"].append({"spec": spec_hash(folder), "new_hits": len(new_hits)})
    write_ledger(folder, ledger)
    if new_hits:
        return f"round {len(ledger['rounds'])}: {len(new_hits)} new hits; ripple the spec again"
    allowed = "verify can pass" if ledger["state"] == "drifted" else "build is allowed"
    return f"round {len(ledger['rounds'])}: nothing new; {allowed}"


def clean_ripple_problems(folder, ledger):
    """Why the spec is not ready to build from; empty when every question is settled and its last ripple was clean."""
    problems = unsettled_question_errors(ledger)
    if not ledger["rounds"]:
        return problems + ["the spec has not been rippled: run ripple"]
    last_round = ledger["rounds"][-1]
    if last_round["new_hits"]:
        problems.append(f"the last ripple added {last_round['new_hits']} new hits: ripple the spec again")
    elif not os.path.exists(spec_path_in(folder)):
        problems.append(f"no {SPEC_NAME} in {folder}: write the spec first")
    elif last_round["spec"] != spec_hash(folder):
        problems.append("the spec changed since its last ripple: ripple it again")
    return problems


def build(folder):
    ledger = read_ledger(folder)
    if ledger["state"] != "planning":
        raise LoopError(f"the loop is at '{ledger['state']}': build comes after a clean ripple, before verify")
    problems = clean_ripple_problems(folder, ledger)
    if problems:
        raise LoopError("\n".join(problems))
    ledger["state"] = "built"
    write_ledger(folder, ledger)
    return "build recorded: verify next"


def verify(folder, result):
    ledger = read_ledger(folder)
    if result not in ("pass", "fail", "drift"):
        raise LoopError("result is pass, fail, or drift")
    if ledger["state"] not in ("built", "drifted"):
        raise LoopError(f"the loop is at '{ledger['state']}': build before verify")
    if result == "fail":
        ledger["state"] = "planning"
        message = "check failed: back to build"
    elif result == "drift":
        ledger["state"] = "drifted"
        ledger["rounds_at_drift"] = len(ledger["rounds"])
        message = "build went beyond the spec: update the spec and ripple it"
    else:
        if ledger["state"] == "drifted" and len(ledger["rounds"]) == ledger["rounds_at_drift"]:
            raise LoopError("the build drifted from the spec: update the spec and ripple it before verify can pass")
        problems = clean_ripple_problems(folder, ledger)
        if problems and ledger["state"] == "built":
            problems.append("record the difference with verify drift, then ripple")
        if problems:
            raise LoopError("\n".join(problems))
        ledger["state"] = "verified"
        message = "verified: build the proof page and send ready"
    write_ledger(folder, ledger)
    return message


def status(folder):
    ledger = read_ledger(folder)
    settled = sum(1 for asked in ledger["questions"] if asked["verdict"])
    return (f"state {ledger['state']}; grill {'needed' if ledger['grill_needed'] else 'not needed'}; "
            f"questions {settled}/{len(ledger['questions'])} settled; ripple rounds {len(ledger['rounds'])}")


def ready_errors(reply):
    folder = os.path.dirname(os.path.abspath(reply["page"]))
    try:
        ledger = read_ledger(folder)
    except LoopError:
        return [f"no {LEDGER_NAME} beside the page: run the loop through loop.py (read 'the loop' in PROTOCOL.md again)"]
    errors = []
    if ledger["state"] != "verified":
        errors.append(f"the loop is at '{ledger['state']}', not verified: finish it with loop.py")
    errors += clean_ripple_problems(folder, ledger)
    if not os.path.exists(spec_path_in(folder)):
        return errors
    sections = spec_sections(spec_path_in(folder))
    if len(reply["atoms"]) != len(atom_lines(sections)):
        errors.append(f"the spec lists {len(atom_lines(sections))} atoms but the record has "
                      f"{len(reply['atoms'])}: list each atom with its PR")
    if len(reply["claims"]) < len(done_lines(sections)):
        errors.append(f"{len(done_lines(sections))} done lines but {len(reply['claims'])} claims: "
                      "one claim for each done line")
    if len(reply["ripples"]) != len(ripple_lines(sections)):
        errors.append(f"the spec lists {len(ripple_lines(sections))} ripples but the record has "
                      f"{len(reply['ripples'])}: list every one")
    impacts = [hit.get("impact") for hit in reply["ripples"] if isinstance(hit, dict)]
    if impacts != sorted(impacts, key=lambda impact: IMPACT_ORDER.get(impact, 2)):
        errors.append("ripples: list high impact first")
    return errors


STEPS = {"start": (start, 3), "question": (question, 3), "answer": (answer, 4), "decide": (decide, 3),
         "ripple": (ripple, 1), "build": (build, 1), "verify": (verify, 2), "status": (status, 1)}


def main():
    arguments = sys.argv[1:]
    if not arguments or arguments[0] not in STEPS or len(arguments) - 1 != STEPS[arguments[0]][1]:
        print(__doc__.strip())
        sys.exit(2)
    try:
        print(f"ok {STEPS[arguments[0]][0](*arguments[1:])}")
        print(f"ledger {os.path.abspath(ledger_path_in(arguments[1]))}")
    except LoopError as error:
        print(error)
        sys.exit(1)


if __name__ == "__main__":
    main()
