#!/usr/bin/env python3
"""Project coordination CLI. Run with -h for commands."""

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import quality_ledger

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "coordination/data/board.sqlite3"
ROLES = tuple(role["key"] for role in json.loads((ROOT / "coordination/roles.json").read_text()))
STATES = ("待办", "进行中", "阻塞", "待验收", "已完成")
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, owner TEXT NOT NULL, acceptance TEXT NOT NULL,
 reviewer TEXT NOT NULL, dependencies TEXT NOT NULL DEFAULT '[]', files TEXT NOT NULL DEFAULT '[]',
 parent TEXT REFERENCES tasks(id), state TEXT NOT NULL DEFAULT '待办', progress TEXT NOT NULL DEFAULT '',
 evidence TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1, updated TEXT NOT NULL, verified TEXT);
CREATE TABLE IF NOT EXISTS events (
 seq INTEGER PRIMARY KEY, task TEXT REFERENCES tasks(id), actor TEXT, action TEXT, note TEXT, time TEXT);
CREATE TABLE IF NOT EXISTS handoffs (
 id INTEGER PRIMARY KEY, task TEXT REFERENCES tasks(id), sender TEXT, recipient TEXT,
 request TEXT, reply TEXT, created TEXT, answered TEXT);
CREATE TABLE IF NOT EXISTS workspaces (
 path TEXT PRIMARY KEY, task TEXT REFERENCES tasks(id), repo TEXT, branch TEXT, container TEXT, mr TEXT);

CREATE TABLE IF NOT EXISTS executions (
 task TEXT PRIMARY KEY REFERENCES tasks(id), path TEXT NOT NULL UNIQUE REFERENCES workspaces(path),
 host TEXT NOT NULL, thread TEXT NOT NULL, branch TEXT NOT NULL, started TEXT NOT NULL,
 UNIQUE(host,thread));

CREATE TABLE IF NOT EXISTS sessions (
 role TEXT NOT NULL, task TEXT NOT NULL, host TEXT NOT NULL, thread TEXT NOT NULL,
 PRIMARY KEY(role,task), UNIQUE(host,thread)
);
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(read=False):
    db = sqlite3.connect(DB.as_uri() + ("?mode=ro" if read else "?mode=rw"), uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def snapshot():
    with connect(True) as db:
        db.execute("BEGIN")
        result = {
            table: [dict(r) for r in db.execute("SELECT * FROM " + table + " ORDER BY " + order)]
            for table, order in [
                ("tasks", "updated DESC,id"),
                ("events", "seq DESC LIMIT 500"),
                ("handoffs", "id DESC"),
                ("workspaces", "path"),
                ("executions", "task"),
            ]
        }
        # Read lifecycle times from the complete ledger, including older workspaces.
        timestamps = {
            row["task"]: row for row in db.execute(
                """SELECT task, MIN(CASE WHEN action='create' THEN time END) AS created_at,
                   MAX(CASE WHEN action='accept' THEN time END) AS completed_at
                   FROM events WHERE action IN ('create', 'accept') GROUP BY task"""
            )
        }
        sessions = list(db.execute("SELECT * FROM sessions ORDER BY role,task"))
    result["project"] = json.loads((ROOT / "coordination/project.json").read_text())
    result["root"] = str(ROOT)
    result["roles"] = json.loads((ROOT / "coordination/roles.json").read_text())
    for role in result["roles"]:
        role["workers"] = []
        for binding in sessions:
            if binding["role"] == role["key"]:
                target = {"hostId": binding["host"], "thread": binding["thread"]}
                if binding["task"]:
                    role["workers"].append(dict(task=binding["task"], **target))
                else:
                    role.update(target)
    for task in result["tasks"]:
        stamp = timestamps.get(task["id"])
        task["created_at"] = stamp["created_at"] if stamp else None
        task["completed_at"] = stamp["completed_at"] if stamp and task["state"] == "已完成" else None
        for field in ("dependencies", "files"):
            task[field] = json.loads(task[field])
    try:
        result["quality"] = quality_ledger.load()
        for task in result["tasks"]:
            task["quality_ids"] = [
                p["id"] for p in quality_ledger.matches(result["quality"]["problems"], task)
            ]
    except (ValueError, OSError, TypeError, KeyError, AttributeError):
        result["quality"] = {"error": "Check the quality ledger"}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("list")
    for cmd in ("create", "update", "handoff", "ack", "workspace", "verify", "accept", "plan"):
        q = sub.add_parser(cmd)
        q.add_argument("id")
        q.add_argument("--actor", choices=ROLES, required=True)
        if cmd == "create":
            for key in ("title", "acceptance", "owner"):
                q.add_argument("--" + key, required=True, choices=ROLES if key == "owner" else None)
            q.add_argument("--parent")
            q.add_argument("--reviewer", choices=("user", *ROLES), default="user")
        else:
            q.add_argument("--version", type=int, required=True)
        if cmd in ("create", "plan"):
            q.add_argument("--depends-on", action="append", default=[])
            q.add_argument("--file", action="append", default=[], help="repo/path, repeatable")
        if cmd == "update":
            q.add_argument("--state", choices=STATES[:-1], required=True)
            q.add_argument("--evidence")
        if cmd in ("update", "handoff", "ack", "verify", "accept"):
            q.add_argument("--note", required=True)
        if cmd == "handoff":
            q.add_argument("--to", choices=ROLES, required=True)
        if cmd == "ack":
            q.add_argument("--handoff-id", type=int, required=True)
        if cmd == "workspace":
            for k in ("path", "repo", "branch"):
                q.add_argument("--" + k, required=True)
            for k in ("container", "mr"):
                q.add_argument("--" + k, default="")
    a = p.parse_args()
    if a.cmd == "init":
        DB.parent.mkdir(exist_ok=True)
        with sqlite3.connect(DB) as db:
            db.executescript(SCHEMA)
        return
    if a.cmd == "list":
        print(json.dumps(snapshot(), ensure_ascii=False, indent=2))
        return
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", a.id):
        raise ValueError("卡号仅使用字母、数字、点、下划线或短横")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        bound = {r["role"] for r in db.execute("SELECT role FROM sessions WHERE task=''")}
        if a.actor not in bound or (a.cmd == "handoff" and a.to not in bound):
            raise ValueError("请先登记角色主会话")
        if a.cmd in ("create", "plan"):
            for dep in a.depends_on:
                if (
                    dep == a.id
                    or not db.execute("SELECT 1 FROM tasks WHERE id=?", (dep,)).fetchone()
                ):
                    raise ValueError("请核对依赖卡号")
                cycle = db.execute(
                    """WITH RECURSIVE chain(id) AS (
                    VALUES(?) UNION SELECT j.value FROM chain c JOIN tasks t ON t.id=c.id,
                    json_each(t.dependencies) AS j) SELECT 1 FROM chain WHERE id=?""",
                    (dep, a.id),
                ).fetchone()
                if cycle:
                    raise ValueError("循环依赖")
            if any(not f.strip() or Path(f).is_absolute() or ".." in Path(f).parts for f in a.file):
                raise ValueError("文件请用 repo/path")
            plan = (json.dumps(sorted(set(a.depends_on))), json.dumps(sorted(set(a.file))))
        stamp = now()
        if a.cmd == "create":
            if a.parent:
                parent = db.execute("SELECT state FROM tasks WHERE id=?", (a.parent,)).fetchone()
                if not parent or parent["state"] == "已完成":
                    raise ValueError("父卡不存在或已完成")
            db.execute(
                "INSERT INTO tasks(id,title,owner,acceptance,parent,updated,reviewer,dependencies,files) VALUES(?,?,?,?,?,?,?,?,?)",
                (a.id, a.title, a.owner, a.acceptance, a.parent, stamp, a.reviewer, *plan),
            )
            note = a.title
        else:
            t = db.execute("SELECT * FROM tasks WHERE id=?", (a.id,)).fetchone()
            if not t or t["version"] != a.version:
                raise ValueError("任务不存在或版本过期，请重新 list")
            note = getattr(a, "note", "")
            if a.cmd == "update":
                if a.actor not in (t["owner"], "coordination"):
                    raise ValueError("由主责角色更新")
                evidence = a.evidence if a.evidence is not None else t["evidence"]
                db.execute(
                    "UPDATE tasks SET state=?,progress=?,evidence=?,verified=NULL WHERE id=?",
                    (a.state, note, evidence, a.id),
                )
            elif a.cmd == "plan":
                if a.actor not in (t["owner"], "coordination"):
                    raise ValueError("仅主责或协调员可调整计划")
                db.execute("UPDATE tasks SET dependencies=?,files=? WHERE id=?", (*plan, a.id))
                note = "已更新依赖和预计修改文件"
            elif a.cmd == "accept":
                expected = "coordination" if t["reviewer"] == "user" else t["reviewer"]
                if (
                    a.actor != expected
                    or t["state"] != "待验收"
                    or not t["evidence"].strip()
                    or not note.strip()
                ):
                    raise ValueError(
                        "请由指定验收人确认待验收卡、证据与决定；用户验收由协调员记录原始决定"
                    )
                if (
                    db.execute(
                        "SELECT 1 FROM tasks WHERE parent=? AND state!='已完成'", (a.id,)
                    ).fetchone()
                    or db.execute(
                        "SELECT 1 FROM handoffs WHERE task=? AND answered IS NULL", (a.id,)
                    ).fetchone()
                    or db.execute("SELECT 1 FROM executions WHERE task=?", (a.id,)).fetchone()
                ):
                    raise ValueError("仍有开放子卡、未确认交接或活动执行")
                db.execute("UPDATE tasks SET state='已完成',progress=? WHERE id=?", (note, a.id))
            elif a.cmd == "verify":
                if a.actor != "coordination":
                    raise ValueError("请由协调员核验")
                db.execute("UPDATE tasks SET verified=? WHERE id=?", (stamp, a.id))
            elif a.cmd == "handoff":
                if a.actor == a.to or t["state"] == "已完成":
                    raise ValueError("请检查接收角色和任务状态")
                db.execute(
                    "INSERT INTO handoffs(task,sender,recipient,request,created) VALUES(?,?,?,?,?)",
                    (a.id, a.actor, a.to, note, stamp),
                )
            elif a.cmd == "ack":
                if (
                    db.execute(
                        "UPDATE handoffs SET reply=?,answered=? WHERE id=? AND task=? AND recipient=? AND answered IS NULL",
                        (note, stamp, a.handoff_id, a.id, a.actor),
                    ).rowcount
                    != 1
                ):
                    raise ValueError("核对交接号、接收角色及回执状态")
            elif a.cmd == "workspace":
                if (
                    not Path(a.path).is_absolute()
                    or not Path(a.path).resolve().is_relative_to(ROOT / "worktrees")
                    or not Path(a.path).is_dir()
                ):
                    raise ValueError("仅可登记本工作区内存在的目录")
                a.path = str(Path(a.path).resolve())
                git = lambda *args: subprocess.check_output(
                    ["git", "-C", a.path, *args], text=True
                ).strip()
                if (
                    Path(git("rev-parse", "--show-toplevel")).resolve() != Path(a.path)
                    or not Path(git("rev-parse", "--path-format=absolute", "--git-common-dir"))
                    .resolve()
                    .is_relative_to(ROOT)
                    or git("symbolic-ref", "--short", "HEAD") != a.branch
                ):
                    raise ValueError("Git 根目录、基础仓或分支与登记不符")
                db.execute(
                    "INSERT INTO workspaces VALUES(?,?,?,?,?,?)",
                    (a.path, a.id, a.repo, a.branch, a.container, a.mr),
                )
                note = a.path
            db.execute("UPDATE tasks SET version=version+1,updated=? WHERE id=?", (stamp, a.id))
        db.execute(
            "INSERT INTO events(task,actor,action,note,time) VALUES(?,?,?,?,?)",
            (a.id, a.actor, a.cmd, note, stamp),
        )
        print(dict(db.execute("SELECT id,state,version FROM tasks WHERE id=?", (a.id,)).fetchone()))


    if a.cmd in ("create", "workspace"):
        board = snapshot()
        task = next(t for t in board["tasks"] if t["id"] == a.id)
        if "error" in board["quality"]:
            print("问题库暂不可用，请稍后复核", file=sys.stderr)
        for problem in board["quality"].get("problems", []):
            if problem["id"] in task.get("quality_ids", []):
                print(problem["id"], problem["title"], problem["prevention"], file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (sqlite3.Error, ValueError, OSError, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
