from __future__ import annotations

import argparse
import os
import signal
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence


DEFAULT_DB = "data/a_share_risk.db"
DEFAULT_COREPACK_HOME = ".cache/corepack"


@dataclass
class StartPlan:
    root: Path
    db_path: Path
    api_url: str
    web_url: str
    corepack_home: Path
    bootstrap_command: list[str]
    install_command: list[str]
    api_command: list[str]
    web_command: list[str]
    should_bootstrap: bool
    should_install_web: bool


def main(argv: Sequence[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if not args:
        args = ["start"]
    elif args[0].startswith("-"):
        args = ["start", *args]

    parser = build_parser()
    parsed = parser.parse_args(args)
    if parsed.command == "start":
        return start_command(parsed)
    parser.error(f"unsupported command: {parsed.command}")
    return 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="a-share-risk", description="Run the local A-share risk workbench.")
    subparsers = parser.add_subparsers(dest="command")
    start = subparsers.add_parser("start", help="Bootstrap SQLite and start API plus Web workbench.")
    start.add_argument("--root", help="Project root. Defaults to the nearest a-share-risk-decomposer workspace.")
    start.add_argument("--db", default=DEFAULT_DB)
    start.add_argument("--api-host", default="127.0.0.1")
    start.add_argument("--api-port", type=int, default=8000)
    start.add_argument("--web-host", default="127.0.0.1")
    start.add_argument("--web-port", type=int, default=3000)
    start.add_argument("--corepack-home", default=DEFAULT_COREPACK_HOME)
    start.add_argument("--no-bootstrap", action="store_true", help="Skip SQLite bootstrap before starting services.")
    start.add_argument("--no-install", action="store_true", help="Do not auto-install frontend dependencies.")
    start.add_argument("--dry-run", action="store_true", help="Print the commands that would run, then exit.")
    return parser


def start_command(args: argparse.Namespace) -> int:
    root = resolve_root(args.root)
    plan = build_start_plan(args, root)
    if args.dry_run:
        print_plan(plan)
        return 0

    ensure_port_free(args.api_host, args.api_port, "API")
    ensure_port_free(args.web_host, args.web_port, "Web")

    env = os.environ.copy()
    env["COREPACK_HOME"] = str(plan.corepack_home)
    env["A_SHARE_API_BASE_URL"] = plan.api_url

    if plan.should_install_web:
        run_step("Installing frontend dependencies", plan.install_command, cwd=root, env=env)
    if plan.should_bootstrap:
        run_step("Preparing SQLite workbench data", plan.bootstrap_command, cwd=root, env=env)

    print(f"API: {plan.api_url}", flush=True)
    print(f"Web: {plan.web_url}", flush=True)
    print("Press Ctrl-C to stop both services.", flush=True)

    api_proc = subprocess.Popen(plan.api_command, cwd=root, env=env)
    web_proc = subprocess.Popen(plan.web_command, cwd=root, env=env)
    processes = [api_proc, web_proc]
    try:
        while True:
            for proc in processes:
                code = proc.poll()
                if code is not None:
                    stop_processes(processes, except_proc=proc)
                    return code
            time.sleep(0.25)
    except KeyboardInterrupt:
        print("\nStopping services...", flush=True)
        stop_processes(processes)
        return 0


def build_start_plan(args: argparse.Namespace, root: Path) -> StartPlan:
    db_path = resolve_path(root, args.db)
    api_url = f"http://{args.api_host}:{args.api_port}"
    web_url = f"http://{args.web_host}:{args.web_port}"
    corepack_home = resolve_path(root, args.corepack_home)
    next_bin = root / "apps" / "web" / "node_modules" / ".bin" / "next"
    should_install_web = not args.no_install and not next_bin.exists()
    should_bootstrap = not args.no_bootstrap
    return StartPlan(
        root=root,
        db_path=db_path,
        api_url=api_url,
        web_url=web_url,
        corepack_home=corepack_home,
        bootstrap_command=[
            sys.executable,
            str(root / "scripts" / "bootstrap_local.py"),
            "--db",
            str(db_path),
        ],
        install_command=[
            "corepack",
            "pnpm",
            "install",
            "--ignore-scripts",
            "--registry=https://registry.npmjs.org",
        ],
        api_command=[
            sys.executable,
            str(root / "scripts" / "serve_api.py"),
            "--db",
            str(db_path),
            "--host",
            args.api_host,
            "--port",
            str(args.api_port),
        ],
        web_command=[
            "corepack",
            "pnpm",
            "--filter",
            "web",
            "exec",
            "next",
            "dev",
            "--hostname",
            args.web_host,
            "--port",
            str(args.web_port),
        ],
        should_bootstrap=should_bootstrap,
        should_install_web=should_install_web,
    )


def resolve_root(value: str | None) -> Path:
    if value:
        root = Path(value).expanduser().resolve()
        validate_root(root)
        return root
    env_root = os.environ.get("A_SHARE_RISK_ROOT")
    if env_root:
        root = Path(env_root).expanduser().resolve()
        validate_root(root)
        return root
    for candidate in [Path.cwd(), *Path.cwd().parents]:
        if is_project_root(candidate):
            return candidate.resolve()
    raise SystemExit("Cannot find project root. Run from the repository or pass --root.")


def validate_root(root: Path) -> None:
    if not is_project_root(root):
        raise SystemExit(f"{root} is not an A-share Risk Decomposer project root.")


def is_project_root(path: Path) -> bool:
    return (path / "pyproject.toml").exists() and (path / "apps" / "web" / "package.json").exists()


def resolve_path(root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else root / path


def ensure_port_free(host: str, port: int, label: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        if sock.connect_ex((host, port)) == 0:
            raise SystemExit(f"{label} port is already in use: {host}:{port}")


def run_step(label: str, command: list[str], *, cwd: Path, env: dict[str, str]) -> None:
    print(f"{label}...", flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def stop_processes(processes: list[subprocess.Popen], except_proc: subprocess.Popen | None = None) -> None:
    for proc in processes:
        if proc is except_proc or proc.poll() is not None:
            continue
        terminate_process(proc)
    deadline = time.time() + 5
    for proc in processes:
        if proc is except_proc:
            continue
        while proc.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        if proc.poll() is None:
            proc.kill()


def terminate_process(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        proc.terminate()
    else:
        proc.send_signal(signal.SIGTERM)


def print_plan(plan: StartPlan) -> None:
    print(f"root={plan.root}")
    print(f"db={plan.db_path}")
    print(f"api={plan.api_url}")
    print(f"web={plan.web_url}")
    print(f"corepack_home={plan.corepack_home}")
    if plan.should_install_web:
        print("install: " + shell_join(plan.install_command))
    if plan.should_bootstrap:
        print("bootstrap: " + shell_join(plan.bootstrap_command))
    print("api_command: " + shell_join(plan.api_command))
    print("web_command: " + shell_join(plan.web_command))


def shell_join(command: list[str]) -> str:
    return " ".join(quote_arg(item) for item in command)


def quote_arg(value: str) -> str:
    if not value or any(char.isspace() for char in value):
        return repr(value)
    return value


if __name__ == "__main__":
    raise SystemExit(main())
