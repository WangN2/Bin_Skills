"""Deliver new project board events to the configured project or actor-specific Feishu groups."""

import base64
import fcntl
import hashlib
import hmac
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
STATE = DATA / "feishu-notify.json"
PROJECT = json.loads((HERE / "project.json").read_text())
PREFIX = os.environ.get("FEISHU_KEYWORD", "")
ACTIONS = {
    "update": "进展更新",
    "handoff": "请求交接",
    "ack": "交接回执",
    "verify": "登记核对",
    "accept": "验收完成",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def send(message, url, secret_file=None):
    if not re.fullmatch(r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[\w-]+", url):
        raise ValueError("unexpected webhook format")
    payload = {"msg_type": "text", "content": {"text": message}}
    if secret_file:
        secret = Path(secret_file).read_text().strip()
        if not secret:
            raise ValueError("签名密钥为空")
        timestamp = str(int(time.time()))
        key = (timestamp + "\n" + secret).encode()
        payload.update(
            timestamp=timestamp,
            sign=base64.b64encode(hmac.new(key, b"", hashlib.sha256).digest()).decode(),
        )
    body = json.dumps(payload).encode()
    req = Request(url, data=body, headers={"Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=10) as response:
        reply = json.load(response)
    code = reply.get("code", reply.get("StatusCode"))
    if code != 0:
        raise Rejected(f"Feishu code {code}")
    return code


class Rejected(Exception):
    pass


def save(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state) + "\n")
    tmp.replace(STATE)


def clean(text):
    text = re.sub(r"https?://\S+/hook/\S+", "[Webhook 已隐藏]", text)
    return text[:900]


def role_routes(path, roles):
    routes = json.loads(Path(path).read_text())
    if not isinstance(routes, dict) or set(routes) != set(roles):
        raise ValueError("飞书路由应覆盖 roles.json 中的每个角色")
    for actor, route in routes.items():
        if not isinstance(route, dict) or not isinstance(route.get("keyword"), str):
            raise ValueError(f"{actor}: invalid route")
        if not route["keyword"].strip() or not re.fullmatch(
            r"https://open\.feishu\.cn/open-apis/bot/v2/hook/[\w-]+", route.get("url", "")
        ):
            raise ValueError(f"{actor}: invalid keyword or webhook")
    return routes


def deliver_channel(db, state, channel, roles, route, actor=None):
    if channel.get("pending"):
        raise RuntimeError(f"投递状态待核对: {channel['pending']}")
    clause = "AND e.actor=?" if actor else ""
    params = (channel["cursor"], actor) if actor else (channel["cursor"],)
    rows = db.execute(
        f"""SELECT e.seq,e.task,e.actor,e.action,e.note,t.title,t.owner,t.state,t.evidence
            FROM events e JOIN tasks t ON t.id=e.task
            WHERE e.seq>? {clause} ORDER BY e.seq LIMIT 16""", params,
    )
    for seq, task, reporter, action, note, title, owner, status, evidence in rows:
        if action in ACTIONS:
            message = (
                f"{route['keyword']} {task} {clean(title)}｜{ACTIONS[action]}\n"
                f"{PROJECT['name']} · {roles[owner]} · 当前卡片状态：{status}\n"
                f"{roles[reporter]}：{clean(note)}"
            )
            if evidence:
                message += "\n验收记录：" + clean(evidence)
            channel["pending"] = seq
            save(state)
            try:
                send(message, route["url"], route.get("secret_file"))
            except (Rejected, HTTPError):
                del channel["pending"]
                save(state)
                raise
            del channel["pending"]
        channel["cursor"] = seq
        save(state)
        if action in ACTIONS:
            time.sleep(0.3)


def run(db, args):
    roles = {r["key"]: r["name"] for r in json.loads((HERE / "roles.json").read_text())}
    path = os.environ.get("FEISHU_ROUTES_FILE")
    routes = role_routes(path, roles) if path else None
    if not routes and (not PREFIX or not os.environ.get("FEISHU_WEBHOOK_FILE")):
        raise ValueError("请配置 FEISHU_ROUTES_FILE 或项目级关键词及 webhook 文件")
    state = json.loads(STATE.read_text()) if STATE.exists() else None
    if args in (["init"], ["switch-to-roles"]):
        boundary = db.execute("SELECT COALESCE(MAX(seq),0) FROM events").fetchone()[0]
        if args == ["init"] and state is not None:
            raise ValueError("already initialized")
        if args == ["switch-to-roles"] and (not routes or not state or "channels" in state):
            raise ValueError("切换需要已有单渠道游标和新角色配置")
        if routes:
            new_state = {"boundary": boundary, "channels": {k: {"cursor": boundary} for k in roles}}
            if state is not None:
                new_state["legacy"] = state
            save(new_state)
        else:
            save({"cursor": boundary, "pending": "init"})
            url = Path(os.environ["FEISHU_WEBHOOK_FILE"]).read_text().strip()
            send(f"{PREFIX} {PROJECT['name']} 工作区通知已接通", url, os.getenv("FEISHU_SECRET_FILE"))
            save({"cursor": boundary})
        print(f"starting cursor={boundary}")
        return
    if args or state is None:
        raise ValueError("请先 init；已有单渠道可用 switch-to-roles 切换")
    if routes:
        if set(state.get("channels", {})) != set(routes):
            raise ValueError("路由与游标不一致；首次切换请使用 switch-to-roles")
        errors = []
        for actor, route in routes.items():
            try:
                deliver_channel(db, state, state["channels"][actor], roles, route, actor)
            except (OSError, RuntimeError, Rejected, ValueError) as exc:
                errors.append(f"{actor}: {type(exc).__name__}")
        if errors:
            raise RuntimeError("请核查各渠道投递状态：" + ", ".join(errors))
    else:
        if "channels" in state:
            raise ValueError("已启用分角色路由，请配置 FEISHU_ROUTES_FILE")
        route = {"keyword": PREFIX, "url": Path(os.environ["FEISHU_WEBHOOK_FILE"]).read_text().strip(),
                 "secret_file": os.getenv("FEISHU_SECRET_FILE")}
        deliver_channel(db, state, state, roles, route)


def main():
    os.umask(0o077)
    with (DATA / "feishu-notify.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if sys.argv[1:]:
                raise RuntimeError("通知器正在运行，请稍后重试管理命令")
            return
        with sqlite3.connect((DATA / "board.sqlite3").as_uri() + "?mode=ro", uri=True) as db:
            run(db, sys.argv[1:])


if __name__ == "__main__":
    try:
        main()
    except (Rejected, RuntimeError, ValueError) as exc:
        sys.exit(str(exc))
    except HTTPError as exc:
        sys.exit(f"Feishu HTTP {exc.code}")
    except OSError as exc:
        sys.exit(f"Failed: {type(exc).__name__}")
