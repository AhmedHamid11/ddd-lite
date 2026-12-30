#!/usr/bin/env python3
"""ddd ontology: one project's terms mapped to the real fields behind them, in <repo>/.ddd/ontology.json.
Subcommands: draft | add | confirm | ignore | split | retarget | questions | report | report | lookup | uses | list | check."""
import argparse
import datetime
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree

SKIPPED_FOLDERS = {".git", "node_modules", ".venv", "venv", "build", "dist", "__pycache__", ".ddd"}
SQL_TABLE_PATTERN = re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?([\w.\"`\[\]]+)\s*\((.*?)\)\s*;",
                               re.IGNORECASE | re.DOTALL)
SQL_NOT_A_COLUMN = {"primary", "foreign", "unique", "constraint", "check", "key", "index"}
PRISMA_MODEL_PATTERN = re.compile(r"^model\s+(\w+)\s*\{(.*?)^\}", re.MULTILINE | re.DOTALL)
PRISMA_FIELD_PATTERN = re.compile(r"^\s*(\w+)\s+([\w\[\]?]+)", re.MULTILINE)
PYTHON_MODEL_PATTERN = re.compile(r"^class\s+(\w+)\(.*?(?:Model|Base)\w*\):\n((?:[ \t]+.*\n|\n)*)", re.MULTILINE)
PYTHON_FIELD_PATTERN = re.compile(r"^[ \t]+(\w+)\s*(?::[^=\n]+)?=\s*(?:models\.|Column\(|mapped_column\()(\w*)",
                                  re.MULTILINE)
MONEY_WORDS = {"amount", "total", "price", "cost", "profit", "margin", "revenue", "discount", "tax", "fee",
               "balance", "rate", "quantity", "qty", "subtotal", "commission", "arr", "mrr", "status", "stage"}
GENERIC_COLUMNS = {"id", "created", "created at", "updated", "updated at", "name", "description", "type"}
SALESFORCE_NAMESPACE = "{http://soap.sforce.com/2006/04/metadata}"


def repo_root():
    probe = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return probe.stdout.strip() if probe.returncode == 0 else os.getcwd()


def data_path():
    return os.path.join(repo_root(), ".ddd", "ontology.json")


def page_path():
    return os.path.join(repo_root(), ".ddd", "ontology.md")


def load():
    if not os.path.exists(data_path()):
        return {"catalog": [], "terms": [], "ignored": []}
    with open(data_path()) as data_file:
        data = json.load(data_file)
    data.setdefault("ignored", [])
    for entry in data["terms"]:
        entry.setdefault("history", [])
        entry.setdefault("origin", "user")
        entry.setdefault("applies", "one")
    return data


EVERYWHERE = "on every object that has it"


def fields_line(entry):
    if entry["applies"] == "all":
        return f"Applies to all of: {', '.join(entry['fields']) or 'none'}"
    return f"Fields (first wins): {', '.join(entry['fields']) or 'none'}"


def render(data):
    lines = ["# Ontology", "", f"Fields in the catalog: {len(data['catalog'])}", ""]
    for term in sorted(data["terms"], key=lambda entry: (entry["term"].lower(), entry["when"].lower())):
        lines.append(f"## {term['term']} — {term['when']} ({term['status']})")
        lines.append(f"Means: {term['means']}")
        lines.append(fields_line(term))
        if term["not"]:
            lines.append(f"Not: {', '.join(term['not'])}")
        if term["aliases"]:
            lines.append(f"Also said as: {', '.join(term['aliases'])}")
        for change in term.get("history", []):
            lines.append(f"Changed {change['date']}: {change['change']} — {change['because']}")
        lines.append("")
    return "\n".join(lines) + "\n"


def save(data):
    os.makedirs(os.path.dirname(data_path()), exist_ok=True)
    for path, content in ((data_path(), json.dumps(data, indent=1) + "\n"), (page_path(), render(data))):
        handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
        with os.fdopen(handle, "w") as temporary_file:
            temporary_file.write(content)
        os.replace(temporary, path)


def source_files(root, suffixes):
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [name for name in subfolders if name not in SKIPPED_FOLDERS]
        for name in names:
            if name.endswith(suffixes):
                yield os.path.join(folder, name)


def read_text(path):
    try:
        with open(path, errors="replace") as source_file:
            return source_file.read()
    except OSError:
        return ""


def split_top_level_commas(body):
    parts, depth, current = [], 0, []
    for character in body:
        depth += character == "("
        depth -= character == ")"
        if character == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
    parts.append("".join(current))
    return parts


def sql_fields(path, relative):
    found = []
    for table, body in SQL_TABLE_PATTERN.findall(read_text(path)):
        table_name = re.sub(r"[\"`\[\]]", "", table).split(".")[-1]
        for definition in split_top_level_commas(body):
            pieces = definition.split()
            if len(pieces) < 2 or re.sub(r"[\"`\[\]]", "", pieces[0]).lower() in SQL_NOT_A_COLUMN:
                continue
            column = re.sub(r"[\"`\[\]]", "", pieces[0])
            found.append({"field": f"{table_name}.{column}", "kind": "sql", "source": relative,
                          "type": pieces[1].lower()})
    return found


def prisma_fields(path, relative):
    found = []
    for model, body in PRISMA_MODEL_PATTERN.findall(read_text(path)):
        for column, column_type in PRISMA_FIELD_PATTERN.findall(body):
            found.append({"field": f"{model}.{column}", "kind": "prisma", "source": relative,
                          "type": column_type.lower()})
    return found


def python_fields(path, relative):
    found = []
    for model, body in PYTHON_MODEL_PATTERN.findall(read_text(path)):
        for column, column_type in PYTHON_FIELD_PATTERN.findall(body):
            found.append({"field": f"{model}.{column}", "kind": "python", "source": relative,
                          "type": column_type.lower() or "column"})
    return found


def salesforce_field(path, relative):
    parts = path.split(os.sep)
    if "fields" not in parts or "objects" not in parts:
        return []
    api_name = parts[-1].replace(".field-meta.xml", "")
    object_name = parts[parts.index("fields") - 1]
    try:
        root = ElementTree.parse(path).getroot()
    except ElementTree.ParseError:
        return []
    entry = {"field": f"{object_name}.{api_name}", "kind": "salesforce", "source": relative}
    for tag in ("label", "type", "formula", "description"):
        node = root.find(SALESFORCE_NAMESPACE + tag)
        if node is not None and node.text:
            entry[tag] = " ".join(node.text.split())
    return [entry]


def discover(root):
    found = []
    for path in source_files(root, (".sql", ".prisma", ".py", ".field-meta.xml")):
        relative = os.path.relpath(path, root)
        if path.endswith(".sql"):
            found += sql_fields(path, relative)
        elif path.endswith(".prisma"):
            found += prisma_fields(path, relative)
        elif path.endswith(".py"):
            found += python_fields(path, relative)
        else:
            found += salesforce_field(path, relative)
    return sorted({entry["field"].lower(): entry for entry in found}.values(), key=lambda entry: entry["field"])


def canonical_field(data, wanted):
    for entry in data["catalog"]:
        if entry["field"].lower() == wanted.lower():
            return entry["field"]
    return None


def closest_fields(data, wanted):
    names = [entry["field"] for entry in data["catalog"]]
    return difflib.get_close_matches(wanted, names, n=3, cutoff=0.4)


def find_term(data, term, when):
    for entry in data["terms"]:
        if entry["term"].lower() == term.lower() and entry["when"].lower() == when.lower():
            return entry
    return None


def column_words(field):
    column = field.split(".")[-1]
    column = re.sub(r"__c$", "", column)
    column = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", column)
    return [word for word in re.split(r"[_\s]+", column.lower()) if word]


def is_interesting(entry, column_counts):
    words = column_words(entry["field"])
    return bool(set(words) & MONEY_WORDS or entry.get("formula") or (" ".join(words) not in GENERIC_COLUMNS and column_counts[" ".join(words)] > 1))


def auto_meaning(entry):
    table = entry["field"].split(".")[0]
    facts = [entry[key] for key in ("description", "formula") if entry.get(key)]
    if facts:
        return f"{entry.get('label', ' '.join(column_words(entry['field'])))} on {table}: " + "; ".join(facts)
    return f"the {' '.join(column_words(entry['field']))} value on {table}, guessed from the field name"


def propose_terms(data):
    data["terms"] = [entry for entry in data["terms"] if not (entry["origin"] == "auto" and entry["status"] == "drafted")]
    column_groups = {}
    for entry in data["catalog"]:
        column_groups.setdefault(" ".join(column_words(entry["field"])), []).append(entry)
    covered = {name.lower() for term in data["terms"] for name in term["fields"] + term["not"]}
    added = 0
    for column_name, entries in column_groups.items():
        entries = [entry for entry in entries if entry["field"].lower() not in covered]
        if not entries or not any(is_interesting(entry, {column_name: len(column_groups[column_name])})
                                  for entry in entries):
            continue
        shared = len({entry["field"].split(".")[0] for entry in entries}) > 1
        label_source = entries[0].get("label") or column_name
        when = EVERYWHERE if shared else f"on {entries[0]['field'].split('.')[0]}"
        if f"{label_source}|{when}".lower() in data["ignored"] or find_term(data, label_source, when):
            continue
        means = (auto_meaning(entries[0]) if not shared else
                 f"the {column_name} value, on {', '.join(entry['field'].split('.')[0] for entry in entries)}; "
                 f"guessed to mean the same on each")
        data["terms"].append({"term": label_source, "when": when, "means": means,
                              "fields": [entry["field"] for entry in entries], "not": [], "aliases": [],
                              "status": "drafted", "origin": "auto", "applies": "all" if shared else "one",
                              "history": [], "updated": datetime.date.today().isoformat()})
        added += 1
    return added


def rename_guess(data, gone_field, previous_names):
    fresh = [entry["field"] for entry in data["catalog"] if entry["field"].lower() not in previous_names]
    close = difflib.get_close_matches(gone_field, fresh, n=1, cutoff=0.6)
    return close[0] if close else None


def run_draft(arguments):
    data = load()
    previous_names = {entry["field"].lower() for entry in data["catalog"]}
    data["catalog"] = discover(repo_root())
    added = propose_terms(data)
    save(data)
    print(f"ok {len(data['catalog'])} fields, {added} terms guessed, in {data_path()}")
    for problem, gone_field in stale_problems(data):
        guess = rename_guess(data, gone_field, previous_names) if previous_names else None
        print(f"stale: {problem}" + (f"; renamed to {guess}? run `ontology.py retarget {gone_field} {guess}`"
                                       if guess else ""))


def run_split(arguments):
    parser = argparse.ArgumentParser(prog="ontology.py split")
    parser.add_argument("term")
    parsed = parser.parse_args(arguments)
    data = load()
    shared = [entry for entry in data["terms"] if entry["term"].lower() == parsed.term.lower()
              and entry["applies"] == "all"]
    if not shared:
        print(f"no shared term: {parsed.term}")
        sys.exit(1)
    for entry in shared:
        data["terms"].remove(entry)
        for name in entry["fields"]:
            table = name.split(".")[0]
            data["terms"].append({**entry, "when": f"on {table}", "fields": [name], "applies": "one",
                                  "status": "drafted", "origin": "user",
                                  "history": entry["history"] + [{"date": datetime.date.today().isoformat(),
                                                                  "change": f"split from {entry['when']}",
                                                                  "because": "the meaning differs per object"}]})
    save(data)
    print(f"ok {parsed.term} split into one entry per object")


def run_ignore(arguments):
    parser = argparse.ArgumentParser(prog="ontology.py ignore")
    parser.add_argument("term")
    parser.add_argument("--when", required=True)
    parsed = parser.parse_args(arguments)
    data = load()
    entry = find_term(data, parsed.term, parsed.when)
    if entry is None:
        print(f"no such term: {parsed.term} / {parsed.when}")
        sys.exit(1)
    data["terms"].remove(entry)
    data["ignored"].append(f"{parsed.term}|{parsed.when}".lower())
    save(data)
    print(f"ok {parsed.term} / {parsed.when} dropped and will not be guessed again")


def run_retarget(arguments):
    parser = argparse.ArgumentParser(prog="ontology.py retarget")
    parser.add_argument("old_field")
    parser.add_argument("new_field")
    parser.add_argument("--because", default="field changed in the project")
    parsed = parser.parse_args(arguments)
    data = load()
    if data["catalog"] and not canonical_field(data, parsed.new_field):
        print(f"no such field: {parsed.new_field}; closest: "
              f"{', '.join(closest_fields(data, parsed.new_field)) or 'none'}")
        sys.exit(1)
    new_name = canonical_field(data, parsed.new_field) or parsed.new_field
    moved = 0
    for entry in data["terms"]:
        for position, name in enumerate(entry["fields"]):
            if name.lower() == parsed.old_field.lower():
                entry["fields"][position] = new_name
                entry["history"].append({"date": datetime.date.today().isoformat(), "because": parsed.because,
                                         "change": f"{parsed.old_field} became {new_name}"})
                entry["updated"] = datetime.date.today().isoformat()
                moved += 1
    if not moved:
        print(f"no term uses {parsed.old_field}")
        sys.exit(1)
    save(data)
    print(f"ok {moved} terms now point at {new_name}")


def open_questions(data):
    questions = []
    for problem, gone_field in stale_problems(data):
        questions.append((4, "stale", problem,
                          f"point it at the new field, or drop it with `ontology.py ignore`"))
    for entry in data["terms"]:
        if entry["status"] != "drafted":
            continue
        label = f"{entry['term']} / {entry['when']}"
        if entry["applies"] == "all":
            questions.append((2, "same-everywhere", f"'{entry['term']}' appears on {', '.join(entry['fields'])}. "
                              f"Does it mean the same on all of them?",
                              "yes, applies to all; confirm it"))
        elif len(entry["fields"]) > 1:
            questions.append((2, "which-wins", f"{label} lists {', '.join(entry['fields'])}. Which one wins, "
                              f"or does it apply to all of them?", f"{entry['fields'][0]} first"))
        else:
            questions.append((1, "confirm", f"Does {label} mean: {entry['means']}? "
                              f"Which look-alike fields is it not?", "confirm as written"))
    return sorted(questions, key=lambda question: -question[0])


def run_questions(arguments):
    parser = argparse.ArgumentParser(prog="ontology.py questions")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    parsed = parser.parse_args(arguments)
    questions = open_questions(load())
    shown = questions[:parsed.limit]
    if parsed.json:
        print(json.dumps([{"kind": kind, "question": text, "recommended": recommended}
                          for _, kind, text, recommended in shown], indent=1))
    else:
        for number, (_, kind, text, recommended) in enumerate(shown, 1):
            print(f"{number}. [{kind}] {text} | recommended: {recommended}")
    print(f"{len(questions)} open questions" + (f", showing {len(shown)}" if len(shown) < len(questions) else ""))
    if not questions:
        print("nothing left to ask")


def run_add(arguments):
    parser = argparse.ArgumentParser(prog="ontology.py add")
    parser.add_argument("term")
    parser.add_argument("--means", required=True)
    parser.add_argument("--when", required=True)
    parser.add_argument("--field", action="append", default=[])
    parser.add_argument("--not", dest="near_misses", action="append", default=[])
    parser.add_argument("--alias", action="append", default=[])
    parser.add_argument("--all", dest="applies_to_all", action="store_true",
                        help="the term means the same on every listed field; none of them wins")
    parser.add_argument("--confirmed", action="store_true")
    parsed = parser.parse_args(arguments)
    data = load()
    fields = []
    for wanted in parsed.field:
        if not data["catalog"]:
            fields.append(wanted)
            continue
        found = canonical_field(data, wanted)
        if not found:
            print(f"no such field: {wanted}; closest: {', '.join(closest_fields(data, wanted)) or 'none'}")
            sys.exit(1)
        fields.append(found)
    entry = find_term(data, parsed.term, parsed.when)
    if entry is None:
        entry = {"term": parsed.term, "when": parsed.when, "history": []}
        data["terms"].append(entry)
    entry.update({"means": parsed.means, "fields": fields, "not": parsed.near_misses,
                  "aliases": parsed.alias, "status": "confirmed" if parsed.confirmed else "drafted",
                  "origin": "user", "applies": "all" if parsed.applies_to_all else "one", "updated": datetime.date.today().isoformat()})
    save(data)
    print(f"ok {parsed.term} / {parsed.when} ({entry['status']})")


def run_confirm(arguments):
    parser = argparse.ArgumentParser(prog="ontology.py confirm")
    parser.add_argument("term")
    parser.add_argument("--when", required=True)
    parsed = parser.parse_args(arguments)
    data = load()
    entry = find_term(data, parsed.term, parsed.when)
    if entry is None:
        print(f"no such term: {parsed.term} / {parsed.when}")
        sys.exit(1)
    entry["status"] = "confirmed"
    entry["updated"] = datetime.date.today().isoformat()
    save(data)
    print(f"ok {parsed.term} / {parsed.when} (confirmed)")


def words(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def term_matches(entry, phrase):
    spoken = phrase.lower()
    for name in [entry["term"], *entry["aliases"]]:
        if name.lower() in spoken or words(name) and words(name) <= words(phrase):
            return True
    return False


def describe(entry):
    return (f"{entry['term']} | when: {entry['when']} | {entry['status']}\n"
            f"  means: {entry['means']}\n"
            f"  {fields_line(entry).lower()}"
            + (f"\n  not: {', '.join(entry['not'])}" if entry["not"] else ""))


def run_lookup(arguments):
    if len(arguments) != 1:
        print('usage: ontology.py lookup "<phrase>"')
        sys.exit(2)
    data = load()
    matches = [entry for entry in data["terms"] if term_matches(entry, arguments[0])]
    if not matches:
        guesses = closest_fields(data, arguments[0].replace(" ", "_"))
        print(f"no term for: {arguments[0]}; draft it with `ontology.py add` from the closest field and list the guess under Decisions; ask the user only before a production write. "
              f"closest fields: {', '.join(guesses) or 'none'}")
        sys.exit(1)
    for entry in matches:
        print(describe(entry))
    different_meanings = [entry for entry in matches if entry["applies"] == "one"]
    if len({entry["when"] for entry in different_meanings}) > 1:
        print("several situations match: use the one the request names; ask only if it names none")
    if any(entry["status"] == "drafted" for entry in matches):
        print("drafted, not confirmed: say so under Decisions; ask the user to confirm only before writing production data")


def run_uses(arguments):
    if len(arguments) != 1:
        print("usage: ontology.py uses <field>")
        sys.exit(2)
    wanted = arguments[0].lower()
    users = [entry for entry in load()["terms"]
             if wanted in [name.lower() for name in entry["fields"] + entry["not"]]]
    for entry in users:
        role = "uses" if wanted in [name.lower() for name in entry["fields"]] else "is a near miss for"
        print(f"{entry['term']} / {entry['when']} {role} {arguments[0]}")
    if not users:
        print(f"no term mentions {arguments[0]}")


def run_list(arguments):
    data = load()
    for entry in data["terms"]:
        print(f"{entry['term']} | {entry['when']} | {', '.join(entry['fields'])} | {entry['status']}")
    print(f"{len(data['terms'])} terms, {len(data['catalog'])} fields in catalog")


def stale_problems(data):
    if not data["catalog"]:
        return []
    known = {entry["field"].lower() for entry in data["catalog"]}
    return [(f"{entry['term']} / {entry['when']} names {name}, which is not in the catalog", name)
            for entry in data["terms"] for name in entry["fields"] if name.lower() not in known]


def run_report(arguments):
    data = load()
    today = datetime.date.today().isoformat()
    changed_today = [entry for entry in data["terms"] if entry.get("updated") == today]
    problems = stale_problems(data)
    for problem, _ in problems:
        print(f"stale: {problem}")
    for entry in changed_today:
        print(f"changed today: {entry['term']} / {entry['when']} ({entry['status']}, {entry['origin']})")
    unsettled = [entry for entry in data["terms"] if entry["status"] == "drafted"]
    print(f"{len(problems)} stale, {len(changed_today)} changed today, {len(unsettled)} still drafted, "
          f"{len(open_questions(data))} open questions")


def run_check(arguments):
    data = load()
    problems = [problem for problem, _ in stale_problems(data)]
    problems += [f"{entry['term']} / {entry['when']} has no field" for entry in data["terms"] if not entry["fields"]]
    for problem in problems:
        print(problem)
    drafted = sum(1 for entry in data["terms"] if entry["status"] == "drafted")
    if problems:
        sys.exit(1)
    print(f"ok {len(data['terms'])} terms, {drafted} drafted")


COMMANDS = {"draft": run_draft, "add": run_add, "confirm": run_confirm, "ignore": run_ignore, "split": run_split,
            "retarget": run_retarget, "questions": run_questions, "report": run_report, "lookup": run_lookup,
            "uses": run_uses, "list": run_list, "check": run_check}


def main():
    arguments = sys.argv[1:]
    if not arguments or arguments[0] not in COMMANDS:
        print("usage: ontology.py draft | add <term> --means --when --field... | confirm|ignore <term> --when | split <term> | retarget <old> <new> | questions | report | "
              'lookup "<phrase>" | uses <field> | list | check')
        sys.exit(2)
    COMMANDS[arguments[0]](arguments[1:])


if __name__ == "__main__":
    main()
