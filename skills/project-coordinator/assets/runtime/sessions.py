"""Register a verified host/chat pair as a role's main or task-specific session."""

import argparse
import json
import sqlite3
import sys

from board import ROLES, connect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["bind", "unbind", "archive-target", "restore-target"])
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("--task", default="", help="omit for the role's main session")
    parser.add_argument("--host", required=True)
    parser.add_argument("--thread", required=True)
    args = parser.parse_args()
    if not args.host.strip() or not args.thread.strip():
        raise ValueError("请先核对真实主机与会话标识")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if args.task:
            task = db.execute("SELECT owner,state FROM tasks WHERE id=?", (args.task,)).fetchone()
            if not task or task["owner"] != args.role:
                raise ValueError("卡号或角色不匹配")
            if args.action in ("archive-target", "restore-target"):
                if (task["state"] == "已完成") != (args.action == "archive-target"):
                    raise ValueError("请先确认任务状态与聊天操作一致")
                binding = db.execute(
                    "SELECT host,thread FROM sessions WHERE role=? AND task=?",
                    (args.role, args.task),
                ).fetchone()
                if not binding or tuple(binding) != (args.host, args.thread):
                    raise ValueError("没有匹配的任务聊天")
                if db.execute("SELECT 1 FROM executions WHERE task=?", (args.task,)).fetchone():
                    raise ValueError("请先 leave")
                print(json.dumps({"hostId": args.host, "threadId": args.thread}))
                return
            if args.action == "bind" and task["state"] == "已完成":
                raise ValueError("任务已关闭")
            if db.execute("SELECT 1 FROM executions WHERE task=?", (args.task,)).fetchone():
                raise ValueError("请先由活动会话 leave")
        elif args.action in ("archive-target", "restore-target"):
            raise ValueError("需要 --task；主会话常驻")
        key = (args.role, args.task, args.host, args.thread)
        if args.action == "bind":
            if not db.execute(
                "SELECT 1 FROM sessions WHERE role=? AND task=? AND host=? AND thread=?", key
            ).fetchone():
                db.execute("INSERT INTO sessions VALUES(?,?,?,?)", key)
        else:
            if db.execute("SELECT 1 FROM executions WHERE host=? AND thread=?", key[2:]).fetchone():
                raise ValueError("请先由活动会话 leave")
            deleted = db.execute(
                "DELETE FROM sessions WHERE role=? AND task=? AND host=? AND thread=?", key
            )
            if not deleted.rowcount:
                raise ValueError("未找到匹配的绑定")
    print(args.action, args.role, args.task or "main", args.host, args.thread)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, sqlite3.Error) as exc:
        sys.exit(str(exc))
