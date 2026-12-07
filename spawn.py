#!/usr/bin/env python3
"""Launch a Mesh-enabled Claude Code agent in a Rex window."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import ntpath
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import time


def command(argv, *, timeout=20):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def rex_json(rex, *args):
    return json.loads(command([*rex, *args, "--json"]))


def key(label):
    return re.sub(r"[^a-z0-9]", "", label.casefold())


def resolve_host(value):
    if value in ("local", "本机", ""):
        return "", ["rex"]
    if "://" in value:
        return value, ["rex", "-S", value]
    hosts = rex_json(["rex"], "hosts")["hosts"]
    matches = [item["host"]["label"] for item in hosts
               if key(item["host"]["label"]) == key(value)]
    if len(matches) != 1:
        raise RuntimeError(f"无法唯一匹配 Rex 主机 {value}，请查看 rex hosts")
    return matches[0], ["rex", "-S", matches[0]]


def workspace(cwd, remote):
    if remote:
        if not cwd:
            # Rex uses the account's home when --cwd is omitted.
            return "", "~"
        module = ntpath if ntpath.splitdrive(cwd)[0] else posixpath
        if not module.isabs(cwd):
            raise RuntimeError("远端 --cwd 必须是绝对路径")
        return cwd, module.normpath(cwd)
    directory = Path(cwd or Path.cwd()).expanduser().resolve(strict=True)
    if not directory.is_dir():
        raise RuntimeError(f"工作目录不可用：{directory}")
    repo = subprocess.run(
        ["git", "-C", str(directory), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True,
    )
    root = repo.stdout.strip() if repo.returncode == 0 else str(directory)
    return str(directory), root


@contextmanager
def session_lock(host, root):
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home()/".local/state"))
    state = state / "mesh-spawn"
    state.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(f"{host}\0{root}".encode()).hexdigest()[:16]
    lock = state / f"rex-{digest}.lock"
    for _ in range(100):
        try:
            lock.mkdir()
            break
        except FileExistsError:
            time.sleep(.1)
    else:
        raise RuntimeError(f"无法取得 Rex 会话锁：{lock}")
    try:
        yield
    finally:
        lock.rmdir()


def mesh_channel():
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
    wrappers = sorted(
        (base / "plugins/cache").glob("*/mesh/*/shell/claude-mesh.ps1"),
        reverse=True,
    )
    for path in wrappers:
        match = re.search(r"plugin:[a-zA-Z0-9@._-]+", path.read_text(encoding="utf-8"))
        if match:
            return match.group()
    raise RuntimeError("未找到 Claude Code 的 Mesh 频道，请先确认 Mesh 插件已安装")


def client_to_show(rex, requested):
    if requested:
        return requested
    apps = [item for item in rex_json(rex, "client", "ls")["clients"]
            if item.get("connection_state") == "connected"
            and item.get("info", {}).get("kind") == "app"]
    if len(apps) == 1:
        return apps[0]["client_id"]
    if sys.platform == "darwin":
        try:
            name = command(["scutil", "--get", "ComputerName"]).strip()
        except (OSError, RuntimeError):
            return ""
        matches = [item["client_id"] for item in apps if item["info"].get("label") == name]
        if len(matches) == 1:
            return matches[0]
    return ""


def prompt_state(rex, block):
    for _ in range(12):
        screen = command([*rex, "capture", "-b", block, "--trim"]).casefold()
        if "quick safety check" in screen and "i trust this folder" in screen:
            return "首次使用工作区，需要在 Rex 确认信任"
        if "bypass permissions" in screen and "accept" in screen:
            return "Claude Code 正在等待权限确认"
        if "channels are not currently available" in screen:
            return "当前 Claude Code 账号的 Mesh 频道不可用"
        if "command not found" in screen or "no such file or directory" in screen:
            return "Rex 无法启动 Claude Code，请检查目标机上的可执行文件"
        if screen.strip():
            time.sleep(.4)
        else:
            time.sleep(.2)
    return ""


def run(args):
    host, rex = resolve_host(args.on)
    identity = rex_json(rex, "whoami")
    if host and identity.get("host_id") == rex_json(["rex"], "whoami").get("host_id"):
        raise RuntimeError(f"Rex 未切换到目标主机：{host}")
    cwd, root = workspace(args.cwd, bool(host))
    project = args.project or re.split(r"[/\\]", root.rstrip("/\\"))[-1] or "mesh"
    slug = re.sub(r"[^a-z0-9]+", "-", project.casefold()).strip("-")[:26] or "project"
    digest = hashlib.sha256(root.encode()).hexdigest()[:8]
    label = f"mesh-{slug}-{digest}"
    title = args.title or args.name
    program = args.program or os.environ.get("MESH_SPAWN_PROGRAM") or "claude"
    argv = [program]
    if args.resume:
        argv.extend(["--resume", args.resume])
    if args.task:
        argv.append(args.task)
    argv.extend(["--channels", mesh_channel()])
    options = ["--keep-open", "--env", f"MESH_SESSION_NAME={args.name}",
               "--env", "MESH_JOIN=always", "--env", "MESH_SESSION_ID="]
    # Keep the target shell tools on PATH even if --program is absolute.
    options.append("--interactive")
    if cwd:
        options.extend(["--cwd", cwd])
        if cwd.startswith("/") and sys.platform != "win32":
            # Rex can fall back to the home directory if --cwd is missing.
            # Refuse to start Claude in a different directory.
            argv = [
                "sh", "-c", 'cd "$1" || exit 1; shift; exec "$@"',
                "mesh-spawn", cwd, *argv,
            ]
    spawn = [*options, "--json", "--", *argv]

    with session_lock(host, root):
        known = rex_json(rex, "ls")["sessions"]
        matching = [item for item in known if item["label"] == label]
        if args.session:
            selected = rex_json(rex, "session", "inspect", args.session)
            session = selected.get("session_id") or args.session
        elif len(matching) == 1:
            session = matching[0]["session_id"]
        elif matching:
            raise RuntimeError("存在多个同名 Rex 会话，请用 --session 指定其中一个")
        else:
            session = ""
        reused = bool(session)
        if reused:
            focus = ["--focus=false"] if args.background else []
            created = json.loads(
                command([*rex, "window", "new", "-s", session, title, *focus, *spawn])
            )
        else:
            initial = json.loads(command([*rex, "new", label, "--window", title, *spawn]))
            session = initial["session_id"]
            created = initial["initial_windows"][0]
    window, block = created["window_id"], created["block_ids"][0]

    visible = False
    display_error = ""
    if not args.background:
        try:
            client = client_to_show(rex, args.client)
            if client:
                command([*rex, "-C", client, "do", "session.select",
                         f"session_id={session}", f"window_id={window}"])
                visible = True
            else:
                display_error = "没有唯一的 Rex 界面客户端，请用 --client 指定"
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
            display_error = str(error)

    try:
        state = prompt_state(rex, block)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        state = f"已创建窗口，读取启动状态失败：{error}"
    return {"route": "rex", "machine": host or "local", "project": project,
            "name": args.name, "title": title, "session_id": session,
            "window_id": window, "block_id": block, "reused": reused,
            "visible": visible, "display_error": display_error,
            "needs_user_action": ("确认" in state), "message": state}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--on", default="local")
    for option in ("cwd", "project", "title", "task", "resume", "session", "client", "program"):
        parser.add_argument(f"--{option}")
    parser.add_argument("--background", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9_-]{1,32}", args.name):
        parser.error("--name 必须为 1 至 32 位小写字母、数字、下划线或连字符")
    if args.background and args.client:
        parser.error("--background 与 --client 互斥")
    try:
        print(json.dumps(run(args), ensure_ascii=False))
    except (OSError, RuntimeError, KeyError, ValueError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
