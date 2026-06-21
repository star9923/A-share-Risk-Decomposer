#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]


@dataclass
class CheckResult:
    name: str
    status: str
    required: bool
    detail: str
    remediation: str = ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check local readiness for A-share Risk Decomposer development.")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero when a required check fails.")
    parser.add_argument("--require-dev-deps", action="store_true", help="Treat FastAPI/Node/Next checks as required.")
    parser.add_argument("--require-module", action="append", default=[], help="Require an additional Python module.")
    parser.add_argument("--skip-socket", action="store_true", help="Skip localhost socket-bind check.")
    args = parser.parse_args(argv)

    report = build_report(
        require_dev_deps=args.require_dev_deps,
        required_modules=args.require_module,
        skip_socket=args.skip_socket,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_text_report(report)
    return 1 if args.strict and report["summary"]["failed_required"] else 0


def build_report(
    *,
    require_dev_deps: bool = False,
    required_modules: list[str] | None = None,
    skip_socket: bool = False,
) -> dict[str, Any]:
    checks: list[CheckResult] = [
        check_python_version(),
        check_python_module("sqlite3", required=True),
        check_python_module("json", required=True),
        check_workspace_file("Makefile"),
        check_workspace_file("openspec/000-foundation/tasks.md"),
        check_workspace_file("harness/scenarios/rebound_outflow.json"),
        check_workspace_file("apps/web/package.json"),
        check_python_module("fastapi", required=require_dev_deps, remediation="Install Python dependencies from pyproject.toml."),
        check_python_module("uvicorn", required=require_dev_deps, remediation="Install Python dependencies from pyproject.toml."),
        check_executable("node", required=require_dev_deps, remediation="Install Node.js before running Next.js."),
        check_executable("npm", required=require_dev_deps, remediation="Install npm with Node.js."),
        check_pnpm(required=False),
        check_next_binary(required=require_dev_deps),
    ]
    for module_name in required_modules or []:
        checks.append(check_python_module(module_name, required=True))
    checks.append(check_socket_bind(required=require_dev_deps, skip=skip_socket))

    summary = summarize(checks)
    return {
        "status": status_from_summary(summary),
        "root": str(ROOT),
        "summary": summary,
        "checks": [asdict(check) for check in checks],
    }


def check_python_version() -> CheckResult:
    required = sys.version_info >= (3, 9)
    return CheckResult(
        name="python>=3.9",
        status="pass" if required else "fail",
        required=True,
        detail=sys.version.split()[0],
        remediation="Install Python 3.9 or newer.",
    )


def check_python_module(module_name: str, required: bool, remediation: str = "") -> CheckResult:
    found = importlib.util.find_spec(module_name) is not None
    return CheckResult(
        name=f"python-module:{module_name}",
        status="pass" if found else "fail",
        required=required,
        detail="available" if found else "not installed",
        remediation=remediation or f"Install Python module {module_name}.",
    )


def check_workspace_file(relative_path: str) -> CheckResult:
    path = ROOT / relative_path
    return CheckResult(
        name=f"workspace:{relative_path}",
        status="pass" if path.exists() else "fail",
        required=True,
        detail="present" if path.exists() else "missing",
        remediation="Run from the repository root or restore the workspace file.",
    )


def check_executable(name: str, required: bool, remediation: str = "") -> CheckResult:
    path = shutil.which(name)
    detail = path or "not found on PATH"
    status = "pass" if path else "fail"
    if path:
        version_ok, version = command_version([path, "--version"])
        if version_ok:
            detail = f"{path} ({version})"
        else:
            status = "fail"
            detail = f"{path} (version check failed: {version or 'no output'})"
    return CheckResult(
        name=f"executable:{name}",
        status=status,
        required=required,
        detail=detail,
        remediation=remediation or f"Install {name} or add it to PATH.",
    )


def check_pnpm(required: bool) -> CheckResult:
    path = shutil.which("pnpm")
    if path:
        version_ok, version = command_version([path, "--version"])
        if version_ok:
            return CheckResult(
                name="executable:pnpm",
                status="pass",
                required=required,
                detail=f"{path} ({version})",
                remediation="Install pnpm if using package.json packageManager.",
            )

    corepack = shutil.which("corepack")
    if corepack:
        env = os.environ.copy()
        env.setdefault("COREPACK_HOME", str(ROOT / ".cache" / "corepack"))
        version_ok, version = command_version([corepack, "pnpm", "--version"], env=env)
        if version_ok:
            return CheckResult(
                name="executable:pnpm",
                status="pass",
                required=required,
                detail=f"{corepack} pnpm ({version}, COREPACK_HOME={env['COREPACK_HOME']})",
                remediation="Install pnpm if using package.json packageManager.",
            )
        detail = f"{corepack} pnpm (version check failed: {version or 'no output'})"
    elif path:
        detail = f"{path} (version check failed)"
    else:
        detail = "not found on PATH"

    return CheckResult(
        name="executable:pnpm",
        status="fail",
        required=required,
        detail=detail,
        remediation="Install pnpm or enable Corepack for the package.json packageManager.",
    )


def check_next_binary(required: bool) -> CheckResult:
    local_next = ROOT / "apps" / "web" / "node_modules" / ".bin" / "next"
    path = shutil.which("next")
    available = local_next.exists() or path is not None
    detail = str(local_next) if local_next.exists() else (path or "not installed")
    return CheckResult(
        name="next-runtime",
        status="pass" if available else "fail",
        required=required,
        detail=detail,
        remediation="Install frontend dependencies in apps/web.",
    )


def check_socket_bind(required: bool, skip: bool) -> CheckResult:
    if skip:
        return CheckResult(
            name="localhost-socket-bind",
            status="skip",
            required=required,
            detail="skipped by --skip-socket",
        )
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            host, port = sock.getsockname()
        return CheckResult(
            name="localhost-socket-bind",
            status="pass",
            required=required,
            detail=f"{host}:{port}",
        )
    except OSError as exc:
        return CheckResult(
            name="localhost-socket-bind",
            status="fail",
            required=required,
            detail=str(exc),
            remediation="Allow localhost socket binding before running API dev servers.",
        )


def command_version(command: list[str], env: dict[str, str] | None = None) -> tuple[bool, str]:
    try:
        result = subprocess.run(command, check=False, text=True, capture_output=True, timeout=5, env=env)
    except Exception as exc:
        return False, str(exc)
    output = (result.stdout or result.stderr).strip().splitlines()
    return result.returncode == 0, output[0] if output else ""


def summarize(checks: list[CheckResult]) -> dict[str, int]:
    return {
        "passed": sum(1 for check in checks if check.status == "pass"),
        "failed_required": sum(1 for check in checks if check.status == "fail" and check.required),
        "failed_optional": sum(1 for check in checks if check.status == "fail" and not check.required),
        "skipped": sum(1 for check in checks if check.status == "skip"),
        "total": len(checks),
    }


def status_from_summary(summary: dict[str, int]) -> str:
    if summary["failed_required"]:
        return "blocked"
    if summary["failed_optional"] or summary["skipped"]:
        return "degraded"
    return "ready"


def print_text_report(report: dict[str, Any]) -> None:
    print(f"Status: {report['status']}")
    print(f"Root: {report['root']}")
    for check in report["checks"]:
        marker = "required" if check["required"] else "optional"
        print(f"- {check['status'].upper()} [{marker}] {check['name']}: {check['detail']}")
        if check["status"] == "fail" and check.get("remediation"):
            print(f"  fix: {check['remediation']}")


if __name__ == "__main__":
    raise SystemExit(main())
