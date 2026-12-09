"""Maintain workspace quality records independently of the task database."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1] / "quality"
FIELDS = {
    "problems": "id date title owner category status cause prevention terms tasks events",
    "reviews": "id title status sha issues impact proof remaining",
    "acceptance": "id title release robot sha asset level runs proof",
}


def validate(kind, row):
    for key in FIELDS[kind].split():
        if key not in row or not isinstance(row[key], str) or not row[key].strip():
            raise ValueError("Expected nonempty string: " + key)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", row["id"]):
        raise ValueError("Invalid identifier")
    if kind == "reviews" and row.get("url") and not re.match(r"^https?://", row["url"]):
        raise ValueError("Expected an HTTP(S) MR link")
    if kind == "problems":
        if not re.fullmatch(r"(?:[A-Za-z0-9_-]+-)?PRB-\d{3,}", row["id"]):
            raise ValueError("Invalid problem ID")
        events = row["events"].splitlines()
        if any(not event.strip() for event in events) or len(set(events)) != len(
            events
        ):
            raise ValueError("Duplicate occurrence")
    if kind == "acceptance":
        if row["level"] not in ("L0", "L1", "L2", "L3", "L4", "L5"):
            raise ValueError("Invalid level")
        runs = row["runs"].splitlines()
        if any(not r.strip() for r in runs):
            raise ValueError("Empty run")
        if len({r.split()[0] for r in runs}) != len(runs):
            raise ValueError("Repeated run")
        if any(
            len(r.split()) < 3 or r.split()[1] not in ("通过", "失败") for r in runs
        ):
            raise ValueError("Expected run ID, result and evidence")
        streak = 0
        for run in runs:
            streak = streak + 1 if run.split()[1] == "通过" else 0
        if row["level"] == "L3" and not any(r.split()[1] == "通过" for r in runs):
            raise ValueError("L3 requires success")
        if row["level"] in ("L4", "L5") and streak < (
            3 if row["level"] == "L4" else 10
        ):
            raise ValueError("Insufficient consecutive successes")
        if row["level"] == "L5" and not row.get("cross_machine_proof"):
            raise ValueError("Missing cross-machine evidence")


def load():
    result = {}
    for kind in FIELDS:
        rows = []
        for path in sorted((ROOT / kind).glob("*.json")):
            record = json.loads(path.read_text())
            validate(kind, record)
            if path.stem != record["id"]:
                raise ValueError("ID mismatch")
            rows.append(record)
        result[kind] = rows
    return result


def matches(problems, task):
    text = (task["title"] + " " + task["acceptance"]).lower()
    return [
        p
        for p in problems
        if task["id"] in p["tasks"].split()
        or any(term.lower() in text for term in p["terms"].split())
    ]


def save(kind, row):
    validate(kind, row)
    (ROOT / kind).mkdir(parents=True, exist_ok=True)
    path = ROOT / kind / (row["id"] + ".json")
    with (ROOT / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        old = json.loads(path.read_text()) if path.exists() else {}
        if row.get("version", 0) != old.get("version", 0):
            raise ValueError("Version conflict, reread record")
        if kind == "reviews":
            known = {p["id"] for p in load()["problems"]}
            if not set(row["issues"].split()) <= known:
                raise ValueError("Unknown problem ID")
        if old and kind == "acceptance":
            if any(old[k] != row[k] for k in ("release", "robot", "sha", "asset")):
                raise ValueError("Use a new record for a different build")
            if (
                not row["runs"].splitlines()[: len(old["runs"].splitlines())]
                == old["runs"].splitlines()
            ):
                raise ValueError("Append runs without replacing prior results")
        row["version"] = old.get("version", 0) + 1
        if old:
            history = ROOT / "history" / kind / path.stem
            history.mkdir(parents=True, exist_ok=True)
            (history / (str(old["version"]) + ".json")).write_bytes(path.read_bytes())
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
            json.dump(row, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(f.name, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["search", "check", "save"])
    parser.add_argument("value", nargs="?", default="")
    args = parser.parse_args()
    if args.command == "save":
        if args.value not in FIELDS:
            parser.error("Choose problems, reviews or acceptance")
        save(args.value, json.load(sys.stdin))
    elif args.command == "search":
        for p in load()["problems"]:
            if any(
                x.lower() in " ".join(map(str, p.values())).lower()
                for x in args.value.split() or [""]
            ):
                print(p["id"], p["title"], p["status"], p["prevention"])
    else:
        print({k: len(v) for k, v in load().items()})
