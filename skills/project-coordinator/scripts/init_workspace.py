#!/usr/bin/env python3
"""Initialize a self-contained coordination workspace using Python 3.9+."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def initialize(root, config):
    roles = config["roles"]
    mode = config.get("mode", "general")
    if mode not in ("general", "engineering", "research"):
        raise ValueError("未知研发模式")
    policy = config.get("workflow", "")
    if not isinstance(policy, str):
        raise ValueError("workflow 必须为文本")
    if not all(
        isinstance(config.get(k), str) and config[k].strip() for k in ("name", "execution_host")
    ):
        raise ValueError("name 和 execution_host 必须是非空字符串")
    session_mode = config.get("session_mode", "per_task")
    if session_mode not in ("per_task", "role"):
        raise ValueError("session_mode 必须为 per_task 或 role")
    repositories = config.get("repositories", {})
    if not isinstance(repositories, dict) or not all(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", k) and isinstance(v, str) and v.strip()
        for k, v in repositories.items()
    ):
        raise ValueError("repositories 应为仓名到 URL 的映射")
    keys = set()
    for role in roles:
        if not all(
            isinstance(role.get(k), str) and role[k].strip() for k in ("key", "name", "scope")
        ):
            raise ValueError("每个角色需要 key、name、scope")
        for field in ("group", "output"):
            if field in role and not isinstance(role[field], str):
                raise ValueError(f"{field} 必须是文本")
        key = role["key"]
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", key) or key in keys or key == "user":
            raise ValueError(f"无效或重复的角色 key: {key}")
        keys.add(key)
    if "coordination" not in keys:
        raise ValueError("请配置 coordination 角色")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise ValueError("目的目录已有内容；请选择空目录，或通过现有工作区 CLI 继续")
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".coord-init-") as temp:
        stage = Path(temp) / "workspace"
        stage.mkdir(mode=0o700)
        coord = stage / "coordination"
        shutil.copytree(
            ASSETS / "runtime", coord, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
        shutil.copyfile(ASSETS / "AGENTS.md", stage / "AGENTS.md")
        quality = stage / "quality"
        for kind in ("problems", "reviews", "acceptance"):
            (quality / kind).mkdir(parents=True)
        shutil.copyfile(ASSETS.parent / "references/quality.md", quality / "README.md")
        project = {k: config[k] for k in ("name", "execution_host")}
        project["mode"] = mode
        if policy.strip():
            with (stage / "AGENTS.md").open("a") as f:
                f.write("\n## 项目运行约定\n\n" + policy.strip() + "\n")
        project["session_mode"] = session_mode
        project["repositories"] = repositories
        (coord / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2))
        definitions = [{k: role[k] for k in ("key", "name", "scope", "group", "output") if k in role} for role in roles]
        (coord / "roles.json").write_text(json.dumps(definitions, ensure_ascii=False, indent=2))
        for role in definitions:
            role_dir = stage / "roles" / role["key"]
            role_dir.mkdir(parents=True)
            (role_dir / "AGENTS.md").write_text(
                f"# {role['name']}\n\n{role['scope']}。按根 AGENTS.md 和任务卡开展工作。"
                "\n主会话和任务会话以 board.py list 的实际绑定为准。开工、MR 更新及验收时按工作区 quality/README.md 复核。\n"
            )
        for directory in ("repos", "worktrees", "evidence"):
            (stage / directory).mkdir()
        subprocess.run([sys.executable, "-B", str(coord / "board.py"), "init"], check=True)
        # POSIX rename also rejects a destination that became nonempty meanwhile.
        stage.rename(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        initialize(args.root.resolve(), json.loads(args.config.read_text()))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(str(exc))
    print(args.root.resolve())
