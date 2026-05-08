"""Device abstraction: real ESP32 over mpremote, or a Python-level mock.

UI doesn't know which one it's talking to.
"""

from __future__ import annotations

import os
import subprocess
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

from .auth import is_mock_mode

ESP32_VIDPID: set[tuple[int, int]] = {
    (0x10C4, 0xEA60),  # CP210x
    (0x1A86, 0x7523),  # CH340
    (0x0403, 0x6001),  # FTDI
}


@dataclass
class PortInfo:
    device: str
    description: str = ""
    is_esp32: bool = False


class Device(ABC):
    """Common interface for real and mock devices."""

    @abstractmethod
    def list_ports(self) -> list[PortInfo]: ...

    @abstractmethod
    def run(self, script_path: Path, port: Optional[str] = None) -> Iterator[str]:
        """Run a script and yield stdout lines (already utf-8 decoded)."""

    @abstractmethod
    def stop(self) -> None: ...

    @property
    @abstractmethod
    def is_mock(self) -> bool: ...


# ---------------------------------------------------------------------------
# Real device (mpremote subprocess)
# ---------------------------------------------------------------------------


class RealDevice(Device):
    """Drives a real ESP32 over USB via the `mpremote` CLI."""

    def __init__(self) -> None:
        self._process: Optional[subprocess.Popen[str]] = None
        self._lock = threading.Lock()

    @property
    def is_mock(self) -> bool:
        return False

    def list_ports(self) -> list[PortInfo]:
        # Try PySide6's QSerialPortInfo first; fall back to a manual scan.
        try:
            from PySide6.QtSerialPort import QSerialPortInfo  # type: ignore

            ports: list[PortInfo] = []
            for p in QSerialPortInfo.availablePorts():
                vid = p.vendorIdentifier() if p.hasVendorIdentifier() else 0
                pid = p.productIdentifier() if p.hasProductIdentifier() else 0
                ports.append(
                    PortInfo(
                        device=p.portName(),
                        description=p.description() or "",
                        is_esp32=(vid, pid) in ESP32_VIDPID,
                    )
                )
            return ports
        except Exception:
            return _list_ports_fallback()

    def run(self, script_path: Path, port: Optional[str] = None) -> Iterator[str]:
        cmd = ["uv", "run", "mpremote"]
        if port:
            cmd += ["connect", port]
        cmd += ["run", str(script_path)]

        with self._lock:
            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )

        proc = self._process
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                yield line.rstrip("\n")
        finally:
            proc.wait()
            with self._lock:
                self._process = None

    def stop(self) -> None:
        with self._lock:
            proc = self._process
        if proc and proc.poll() is None:
            proc.terminate()


def _list_ports_fallback() -> list[PortInfo]:
    """Fallback when QSerialPortInfo isn't available (e.g. headless tests)."""
    try:
        import serial.tools.list_ports as listports  # type: ignore

        out: list[PortInfo] = []
        for p in listports.comports():
            vid = p.vid or 0
            pid = p.pid or 0
            out.append(
                PortInfo(
                    device=p.device,
                    description=p.description or "",
                    is_esp32=(vid, pid) in ESP32_VIDPID,
                )
            )
        return out
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Mock device — runs the script in-process via mock_runtime
# ---------------------------------------------------------------------------


class MockDevice(Device):
    """Pretends to be an ESP32. Executes generated MicroPython locally."""

    def __init__(self, *, fast_forward: bool = False) -> None:
        self._stopped = False
        self._fast_forward = fast_forward
        # Live-edited by the UI: button presses, slider drags, etc.
        self._user_inputs: dict = {}

    @property
    def is_mock(self) -> bool:
        return True

    def list_ports(self) -> list[PortInfo]:
        return [PortInfo(device="MOCK", description="Mock ESP32", is_esp32=True)]

    def set_input(self, key: str, value) -> None:
        """Inject a simulated input (button_a/button_b: 0|1, pot/light: int)."""
        self._user_inputs[key] = value

    def run(self, script_path: Path, port: Optional[str] = None) -> Iterator[str]:
        from .mock_runtime import simulate_script

        self._stopped = False
        for line in simulate_script(
            script_path.read_text(encoding="utf-8"),
            fast_forward=self._fast_forward,
            should_stop=lambda: self._stopped,
            user_inputs=self._user_inputs,
        ):
            yield line

    def stop(self) -> None:
        self._stopped = True


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def make_device(*, mock: Optional[bool] = None, fast_forward: bool = False) -> Device:
    """Pick Real or Mock based on env, CLI flag, or explicit override."""
    if mock is None:
        mock = is_mock_mode() or os.getenv("PYTEST_CURRENT_TEST") is not None
    if mock:
        return MockDevice(fast_forward=fast_forward)
    return RealDevice()
