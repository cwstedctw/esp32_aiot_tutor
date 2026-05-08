"""Environment health check.

Used by both the setup wizard (one-shot) and the running app
(re-runnable from a menu). Each check returns a CheckResult that the UI
can render and optionally bind a "Fix" button to.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal, Optional

from .auth import detect_provider

Status = Literal["ok", "warning", "error"]


@dataclass
class CheckResult:
    name: str
    status: Status
    message_zh: str
    message_en: str
    fix_action: Optional[Callable[[], bool]] = None


# ----------------------------------------------------------------------


def check_python_version() -> CheckResult:
    if sys.version_info >= (3, 11):
        return CheckResult(
            "Python", "ok",
            f"Python {sys.version_info.major}.{sys.version_info.minor} OK",
            f"Python {sys.version_info.major}.{sys.version_info.minor} OK",
        )
    return CheckResult(
        "Python", "error",
        f"需要 Python 3.11+，現在是 {sys.version_info.major}.{sys.version_info.minor}",
        f"Python 3.11+ required, got {sys.version_info.major}.{sys.version_info.minor}",
    )


def check_uv_installed() -> CheckResult:
    if shutil.which("uv"):
        return CheckResult("uv", "ok", "uv 已安裝", "uv installed")
    return CheckResult(
        "uv", "error",
        "找不到 uv，請執行 setup.bat",
        "uv not found — run setup.bat",
    )


def check_provider_configured() -> CheckResult:
    cfg = detect_provider()
    if cfg.is_configured:
        return CheckResult(
            f"AI ({cfg.name})", "ok",
            f"AI 服務 ({cfg.name}) 已設定",
            f"AI provider ({cfg.name}) configured",
        )
    return CheckResult(
        "AI provider", "error",
        "找不到 AI 金鑰，請編輯 .env 填入 API Key",
        "No AI key — edit .env to add an API key",
    )


def check_internet(host: str = "1.1.1.1", port: int = 443, timeout: float = 2.0) -> CheckResult:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return CheckResult("Internet", "ok", "網路連線正常", "Internet OK")
    except OSError:
        return CheckResult(
            "Internet", "warning",
            "沒有網路 — 模擬模式可以用，但 AI 需要網路",
            "No internet — mock mode works but AI needs internet",
        )


def check_esp32_port() -> CheckResult:
    # Lazy import so this works even if PySide6 isn't installed.
    try:
        from .device import RealDevice

        ports = RealDevice().list_ports()
    except Exception as exc:
        return CheckResult(
            "ESP32 port", "warning",
            f"無法掃描 COM port：{exc}",
            f"Could not scan COM ports: {exc}",
        )

    esp32_ports = [p for p in ports if p.is_esp32]
    if esp32_ports:
        names = ", ".join(p.device for p in esp32_ports)
        return CheckResult(
            "ESP32 port", "ok",
            f"找到 ESP32：{names}",
            f"ESP32 found at {names}",
        )
    return CheckResult(
        "ESP32 port", "warning",
        "沒偵測到 ESP32（沒接也可以用模擬模式）",
        "No ESP32 detected (mock mode still works)",
    )


def check_firmware_repo() -> CheckResult:
    repo = Path(__file__).resolve().parent.parent.parent.parent / "esp32_11402AIOT"
    pins = repo / "lib" / "kit_pins.py"
    if pins.exists():
        return CheckResult(
            "firmware repo", "ok",
            f"找到韌體 repo：{repo.name}",
            f"firmware repo found: {repo.name}",
        )
    return CheckResult(
        "firmware repo", "warning",
        "找不到 esp32_11402AIOT 兄弟資料夾（會用內建 fallback）",
        "esp32_11402AIOT sibling folder not found (using fallback)",
    )


def check_mpremote() -> CheckResult:
    try:
        out = subprocess.run(
            ["uv", "run", "mpremote", "--help"],
            capture_output=True, text=True, timeout=10,
        )
        if out.returncode == 0:
            return CheckResult("mpremote", "ok", "mpremote 可用", "mpremote OK")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return CheckResult(
        "mpremote", "warning",
        "mpremote 不可用 — 模擬模式仍可用",
        "mpremote unavailable — mock mode still works",
    )


# ----------------------------------------------------------------------


def run_env_check() -> list[CheckResult]:
    """Run all checks. Order matters: cheap/important first."""
    return [
        check_python_version(),
        check_uv_installed(),
        check_provider_configured(),
        check_internet(),
        check_firmware_repo(),
        check_mpremote(),
        check_esp32_port(),
    ]


def format_report(results: list[CheckResult], locale: str = "zh-TW") -> str:
    """Single-string summary suitable for setup.log or CLI display."""
    icons = {"ok": "✅", "warning": "⚠️", "error": "❌"}
    lines: list[str] = []
    for r in results:
        msg = r.message_zh if locale.startswith("zh") else r.message_en
        lines.append(f"{icons[r.status]} [{r.name}] {msg}")
    return "\n".join(lines)
