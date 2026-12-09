"""Bind, check or release the active execution context of a registered coding task."""

import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from board import ROOT, connect, now


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["enter", "check", "leave"])
    parser.add_argument("task")
    parser.add_argument("--host", required=True, help="Codex host ID")
    parser.add_argument("--thread", required=True, help="Codex chat ID")
    parser.add_argument("--path", type=Path, help="registered remote worktree root")
    args = parser.parse_args()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT owner,state FROM tasks WHERE id=?", (args.task,)).fetchone()
        if not row:
            raise ValueError("任务未登记")
        project = json.loads((ROOT / "coordination/project.json").read_text())
        fallback = "" if project.get("session_mode", "role") == "role" else args.task
        session = db.execute(
            "SELECT host,thread FROM sessions WHERE role=? AND task IN (?,?) ORDER BY length(task) DESC LIMIT 1",
            (row["owner"], args.task, fallback),
        ).fetchone()
        if args.command != "leave" and (not session or tuple(session) != (args.host, args.thread)):
            raise ValueError("任务与登记会话不符")
        active = db.execute("SELECT * FROM executions WHERE task=?", (args.task,)).fetchone()
        if active and (active["host"], active["thread"]) != (args.host, args.thread):
            raise ValueError("该任务已由其他会话占用")
        if args.command == "leave":
            if not active:
                raise ValueError("没有活动绑定")
            db.execute("DELETE FROM executions WHERE task=?", (args.task,))
        else:
            if row["state"] == "已完成":
                raise ValueError("任务已关闭")
            if not args.path or not args.path.is_absolute():
                raise ValueError("需要远程 worktree 绝对路径")
            path = args.path.resolve(strict=True)
            if not path.is_relative_to(ROOT / "worktrees"):
                raise ValueError("只允许新工作区 worktrees 内的代码任务")
            ws = db.execute(
                "SELECT branch FROM workspaces WHERE path=? AND task=?", (str(path), args.task)
            ).fetchone()
            if not ws:
                raise ValueError("路径与任务登记不符")

            def git(*cmd):
                return subprocess.check_output(["git", "-C", str(path), *cmd], text=True).strip()

            if Path(git("rev-parse", "--show-toplevel")).resolve() != path or not Path(
                git("rev-parse", "--path-format=absolute", "--git-common-dir")
            ).resolve().is_relative_to(ROOT):
                raise ValueError("Git 根路径或基础仓超出任务范围")
            if git("symbolic-ref", "--short", "HEAD") != ws["branch"]:
                raise ValueError("分支与任务登记不符")
            if active and (active["path"], active["branch"]) != (str(path), ws["branch"]):
                raise ValueError("活动绑定与登记路径或分支不符")
            if not active:
                if args.command == "check":
                    raise ValueError("请先 enter")
                db.execute(
                    "INSERT INTO executions VALUES(?,?,?,?,?,?)",
                    (args.task, str(path), args.host, args.thread, ws["branch"], now()),
                )
        print(args.command, args.task, args.thread)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sqlite3.Error, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
