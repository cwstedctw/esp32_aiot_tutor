"""Qt bridge: exposes a single Bridge object to QML.

The Bridge owns the chat model, the running provider, the device, and
spawns worker threads for AI streaming and device runs. QML calls into
the bridge via slots; the bridge emits Qt signals back.
"""

from __future__ import annotations

import logging
import re
import sys
import tempfile
import threading
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    QObject,
    Qt,
    QThread,
    QTimer,
    Signal,
    Slot,
)

from .backend import safety
from .backend.ai_engine import Provider, make_provider
from .backend.auth import detect_provider, get_locale, is_mock_mode
from .backend.device import Device, RealDevice, make_device
from .backend.env_check import format_report, run_env_check
from .backend.i18n import t
from .backend.stdout_translator import translate_run
from .prompts import build_system_prompt


# ---------------------------------------------------------------------------
# Chat model
# ---------------------------------------------------------------------------


class ChatModel(QAbstractListModel):
    RoleRole = Qt.UserRole + 1
    TextRole = Qt.UserRole + 2
    CodeRole = Qt.UserRole + 3

    def __init__(self) -> None:
        super().__init__()
        self._items: list[dict] = []

    def roleNames(self) -> dict[int, bytes]:  # type: ignore[override]
        return {
            self.RoleRole: b"role",
            self.TextRole: b"text",
            self.CodeRole: b"code",
        }

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # type: ignore[override]
        return len(self._items)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):  # type: ignore[override]
        if not index.isValid():
            return None
        item = self._items[index.row()]
        if role == self.RoleRole:
            return item["role"]
        if role == self.TextRole:
            return item.get("text", "")
        if role == self.CodeRole:
            return item.get("code", "")
        return None

    # Public API ------------------------------------------------------

    def append(self, role: str, text: str = "", code: str = "") -> int:
        self.beginInsertRows(QModelIndex(), len(self._items), len(self._items))
        self._items.append({"role": role, "text": text, "code": code})
        self.endInsertRows()
        return len(self._items) - 1

    def update(self, row: int, *, text: Optional[str] = None, code: Optional[str] = None) -> None:
        if not (0 <= row < len(self._items)):
            return
        if text is not None:
            self._items[row]["text"] = text
        if code is not None:
            self._items[row]["code"] = code
        idx = self.index(row)
        self.dataChanged.emit(idx, idx, [self.TextRole, self.CodeRole])


# ---------------------------------------------------------------------------
# Worker threads
# ---------------------------------------------------------------------------


class GenerateThread(QThread):
    token = Signal(str)
    done = Signal(str)              # full code (raw, before strip)
    failed = Signal(str, str)       # (kid_message_zh, kid_message_en)

    # Errors that mean "AI is busy, retry shortly".
    _TRANSIENT_HINTS = ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED",
                        "overloaded", "rate limit", "rate_limit", "high demand")

    def __init__(self, provider: Provider, system: str, user: str) -> None:
        super().__init__()
        self._provider = provider
        self._system = system
        self._user = user

    def run(self) -> None:  # type: ignore[override]
        import time as _time

        last_err: Optional[Exception] = None
        for attempt in range(3):
            try:
                buf: list[str] = []
                for chunk in self._provider.stream(self._system, self._user):
                    buf.append(chunk)
                    self.token.emit(chunk)
                self.done.emit("".join(buf))
                return
            except Exception as exc:
                last_err = exc
                err_text = str(exc)
                log.warning("AI attempt %d failed: %s", attempt + 1, err_text)
                if any(h in err_text for h in self._TRANSIENT_HINTS) and attempt < 2:
                    _time.sleep(1.5 * (attempt + 1))   # back off 1.5s, 3s
                    continue
                break

        # Pick a friendly message based on the error class.
        zh, en = self._classify_error(last_err)
        self.failed.emit(zh, en)

    @classmethod
    def _classify_error(cls, exc: Optional[Exception]) -> tuple[str, str]:
        text = str(exc) if exc else ""
        if any(h in text for h in cls._TRANSIENT_HINTS):
            return ("🤖 AI 老師現在很忙，請等一下再試一次。",
                    "🤖 The AI tutor is busy right now — try again in a moment.")
        if "401" in text or "Unauthorized" in text or "API key" in text.lower():
            return ("🔑 AI 金鑰有問題，請老師檢查 .env 檔。",
                    "🔑 AI key looks wrong — ask the teacher to check .env.")
        if "timeout" in text.lower() or "timed out" in text.lower():
            return ("🌐 網路有點慢，再試一次看看。",
                    "🌐 Network is slow — try again.")
        if "ConnectionError" in text or "DNS" in text or "getaddrinfo" in text:
            return ("🌐 連不到 AI 服務，請檢查網路。",
                    "🌐 Can't reach the AI service — check your internet.")
        # Fallback: still don't show raw JSON to kids.
        return ("😣 AI 出了點小問題，再試一次吧。",
                "😣 The AI had a small hiccup — try again.")


class VoiceThread(QThread):
    """Capture one utterance off the UI thread."""
    transcribed = Signal(str)
    failed = Signal(str)

    def __init__(self, locale: str) -> None:
        super().__init__()
        self._locale = locale

    def run(self) -> None:  # type: ignore[override]
        from .backend.voice_input import listen_once

        result = listen_once(locale=self._locale)
        if result.ok:
            self.transcribed.emit(result.text)
        else:
            msg = result.error_zh if self._locale == "zh-TW" else result.error_en
            self.failed.emit(msg)


class RunThread(QThread):
    line = Signal(str)
    boardEvent = Signal(str, str)   # (key, state)  e.g. ("led_red", "on") or ("neopixel_0", "#ff0000")
    done = Signal(str, str)         # (friendly_message, raw_log)
    failed = Signal(str)

    # pin id -> board state key
    _PIN_TO_KEY = {
        16: "led_red",
        12: "led_yellow",
        13: "led_green",
        14: "buzzer",
        25: "relay",
        39: "light",
        34: "pot",
        15: "dht11",
    }

    # Compile once at class load — the run() loop hits these for every event line.
    _PIN_RE       = re.compile(r"EVENT pin=(\d+) action=(\w+)")
    _NP_RE        = re.compile(r"EVENT neopixel idx=(\d+) rgb=(\d+),(\d+),(\d+)")
    _DHT_RE       = re.compile(r"EVENT dht ")
    _PWM_RE       = re.compile(r"EVENT pwm pin=(\d+) ")
    _OLED_TEXT_RE = re.compile(r"EVENT oled text x=(\d+) y=(\d+) value=(.*)$")
    _OLED_CLEAR_RE = re.compile(r"EVENT oled clear")
    _OLED_SHOW_RE  = re.compile(r"EVENT oled show")

    def __init__(self, device: Device, script_path: Path, port: Optional[str], locale: str) -> None:
        super().__init__()
        self._device = device
        self._script_path = script_path
        self._port = port
        self._locale = locale
        self._lines: list[str] = []

    def run(self) -> None:  # type: ignore[override]
        try:
            for line in self._device.run(self._script_path, self._port):
                self._lines.append(line)
                self.line.emit(line)
                self._dispatch_event(line)

            friendly, _summary = translate_run(self._lines, self._locale)  # type: ignore[arg-type]
            self.done.emit(friendly, "\n".join(self._lines))
        except Exception as exc:
            self.failed.emit(str(exc))

    def _dispatch_event(self, line: str) -> None:
        m = self._PIN_RE.search(line)
        if m:
            key = self._PIN_TO_KEY.get(int(m.group(1)))
            action = m.group(2)
            if key and action in ("on", "off"):
                self.boardEvent.emit(key, action)
            elif key and action in ("read", "adc"):
                self.boardEvent.emit(key, "read")
            return

        m = self._NP_RE.search(line)
        if m:
            idx, r, g, b = (int(x) for x in m.groups())
            self.boardEvent.emit(f"neopixel_{idx}", _scale_rgb_for_screen(r, g, b))
            return

        if self._DHT_RE.search(line):
            self.boardEvent.emit("dht11", "read")
            return

        m = self._PWM_RE.search(line)
        if m:
            key = self._PIN_TO_KEY.get(int(m.group(1)))
            if key:
                self.boardEvent.emit(key, "off" if "deinit" in line else "on")
            return

        m = self._OLED_TEXT_RE.search(line)
        if m:
            self.boardEvent.emit("oled", f"text|{m.group(1)}|{m.group(2)}|{m.group(3)}")
            return
        if self._OLED_CLEAR_RE.search(line):
            self.boardEvent.emit("oled", "clear")
            return
        if self._OLED_SHOW_RE.search(line):
            self.boardEvent.emit("oled", "show")


# Real LEDs at low duty (e.g. value 64) are visible to the eye but a screen
# Rectangle at #400000 looks almost black. Scale the brightest channel to 255
# so kids can SEE the flash; hue is preserved.
def _scale_rgb_for_screen(r: int, g: int, b: int) -> str:
    mx = max(r, g, b)
    if mx == 0:
        return "#1F2937"
    s = 255.0 / mx
    return f"#{int(r * s):02x}{int(g * s):02x}{int(b * s):02x}"


# ---------------------------------------------------------------------------
# Bridge object exposed to QML
# ---------------------------------------------------------------------------


class Bridge(QObject):
    busyChanged = Signal()
    deviceConnectedChanged = Signal()
    deviceRunningChanged = Signal()
    statusLabelChanged = Signal()
    providerLabelChanged = Signal()
    portsChanged = Signal()
    mockModeChanged = Signal()
    ledRedOnChanged = Signal()
    ledYellowOnChanged = Signal()
    ledGreenOnChanged = Signal()
    buzzerOnChanged = Signal()
    relayOnChanged = Signal()
    buttonAOnChanged = Signal()
    buttonBOnChanged = Signal()
    np0ColorChanged = Signal()
    np1ColorChanged = Signal()
    np2ColorChanged = Signal()
    oledLinesChanged = Signal()
    listeningChanged = Signal()
    voiceTextReady = Signal(str)

    def __init__(self, *, mock: bool = False) -> None:
        super().__init__()
        self._locale = get_locale()
        self._mock = mock or is_mock_mode()
        self._device: Device = make_device(mock=self._mock)
        self._provider: Optional[Provider] = make_provider()
        self._chat = ChatModel()
        self._busy = False
        self._running = False
        self._selected_port: Optional[str] = None
        self._available_ports: list[str] = []
        self._gen_thread: Optional[GenerateThread] = None
        self._run_thread: Optional[RunThread] = None
        # Individual board state with per-signal notify so QML bindings refresh
        # reliably (a single QVariantMap doesn't propagate inner mutations).
        self._led_red = False
        self._led_yellow = False
        self._led_green = False
        self._buzzer_on = False
        self._relay_on = False
        self._button_a = False
        self._button_b = False
        # Latch a minimum hold duration so quick clicks aren't missed by
        # AI-generated polling loops (which often sleep_ms(200)).
        self._button_press_ms: dict[str, float] = {}
        self._MIN_HOLD_MS = 350
        self._np_colors = ["#1F2937", "#1F2937", "#1F2937"]
        # OLED has a "framebuffer" (what text() writes to) and a "display"
        # (what's actually on screen, updated only by show()).
        self._oled_framebuffer: list[str] = []
        self._oled_lines: list[str] = []
        self._listening = False
        self._voice_thread: Optional[QThread] = None
        self._lock = threading.Lock()

        # Greeting
        self._chat.append("ai", t("ai.greeting", self._locale))

        if self._provider is None:
            self._chat.append("system", t("ai.no_provider", self._locale))

        self.refreshPorts()

    # ---- Properties for QML ----

    @Property(QObject, constant=True)
    def chatModel(self) -> ChatModel:
        return self._chat

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        return self._busy

    @Property(bool, notify=deviceConnectedChanged)
    def deviceConnected(self) -> bool:
        return self._mock or any(self._available_ports)

    @Property(bool, notify=deviceRunningChanged)
    def deviceRunning(self) -> bool:
        return self._running

    @Property(bool, notify=mockModeChanged)
    def mockMode(self) -> bool:
        return self._mock

    @Property(str, notify=statusLabelChanged)
    def statusLabel(self) -> str:
        if self._mock:
            return t("status.mock", self._locale)
        if self._running:
            return t("status.running", self._locale)
        if self._available_ports:
            port = self._selected_port or self._available_ports[0]
            return f"{t('status.connected', self._locale)} ({port})"
        return t("status.disconnected", self._locale)

    @Property(str, notify=providerLabelChanged)
    def providerLabel(self) -> str:
        if self._provider is None:
            return t("ai.no_provider", self._locale)
        return f"AI: {self._provider.name}"

    @Property("QVariantList", notify=portsChanged)
    def availablePorts(self) -> list[str]:
        return self._available_ports

    # Individual board-state properties for QML — each has its own notify
    # signal so bindings update reliably across threads / property types.
    @Property(bool, notify=ledRedOnChanged)
    def ledRedOn(self) -> bool: return self._led_red

    @Property(bool, notify=ledYellowOnChanged)
    def ledYellowOn(self) -> bool: return self._led_yellow

    @Property(bool, notify=ledGreenOnChanged)
    def ledGreenOn(self) -> bool: return self._led_green

    @Property(bool, notify=buzzerOnChanged)
    def buzzerOn(self) -> bool: return self._buzzer_on

    @Property(bool, notify=relayOnChanged)
    def relayOn(self) -> bool: return self._relay_on

    @Property(bool, notify=buttonAOnChanged)
    def buttonAOn(self) -> bool: return self._button_a

    @Property(bool, notify=buttonBOnChanged)
    def buttonBOn(self) -> bool: return self._button_b

    @Property(str, notify=np0ColorChanged)
    def np0Color(self) -> str: return self._np_colors[0]

    @Property(str, notify=np1ColorChanged)
    def np1Color(self) -> str: return self._np_colors[1]

    @Property(str, notify=np2ColorChanged)
    def np2Color(self) -> str: return self._np_colors[2]

    @Property("QVariantList", notify=oledLinesChanged)
    def oledLines(self) -> list: return self._oled_lines

    @Property(bool, notify=listeningChanged)
    def listening(self) -> bool:
        return self._listening

    # ---- Slots ----

    @Slot()
    def refreshPorts(self) -> None:
        ports = self._device.list_ports()
        # Prefer ESP32-tagged ports first, then everything else.
        esp = [p.device for p in ports if p.is_esp32]
        rest = [p.device for p in ports if not p.is_esp32]
        self._available_ports = esp + rest
        if self._available_ports and self._selected_port not in self._available_ports:
            self._selected_port = self._available_ports[0]
        self.portsChanged.emit()
        self.deviceConnectedChanged.emit()
        self.statusLabelChanged.emit()

    @Slot(str)
    def selectPort(self, port: str) -> None:
        self._selected_port = port
        self.statusLabelChanged.emit()

    @Slot(str)
    def submit(self, user_text: str) -> None:
        if self._busy:
            return

        check = safety.check_request(user_text)
        if not check.ok:
            self._chat.append("kid", user_text)
            msg = check.reason_zh if self._locale == "zh-TW" else check.reason_en
            self._chat.append("ai", msg)
            return

        if self._provider is None:
            self._chat.append("kid", user_text)
            self._chat.append("ai", t("ai.no_provider", self._locale))
            return

        self._chat.append("kid", user_text)
        ai_row = self._chat.append("ai", t("ai.thinking", self._locale))

        system = build_system_prompt(self._locale)
        self._set_busy(True)

        self._gen_thread = GenerateThread(self._provider, system, user_text)
        self._gen_thread.token.connect(self._on_token(ai_row))
        self._gen_thread.done.connect(self._on_generate_done(ai_row))
        self._gen_thread.failed.connect(self._on_generate_failed(ai_row))
        self._gen_thread.start()

    @Slot()
    def stop(self) -> None:
        self._device.stop()

    @Slot()
    def runEnvCheck(self) -> None:
        results = run_env_check()
        report = format_report(results, self._locale)
        self._chat.append("system", report)

    @Slot(str, bool)
    def setButton(self, which: str, pressed: bool) -> None:
        import time as _time
        key = "button_a" if which == "a" else "button_b"

        if pressed:
            self._button_press_ms[key] = _time.time() * 1000
            self._apply_button(which, key, True)
        else:
            held_ms = _time.time() * 1000 - self._button_press_ms.get(key, 0)
            delay_ms = max(0, int(self._MIN_HOLD_MS - held_ms))
            if delay_ms > 0:
                QTimer.singleShot(delay_ms, lambda: self._apply_button(which, key, False))
            else:
                self._apply_button(which, key, False)

    def _apply_button(self, which: str, key: str, pressed: bool) -> None:
        from .backend.device import MockDevice
        if isinstance(self._device, MockDevice):
            self._device.set_input(key, 0 if pressed else 1)
        if which == "a" and self._button_a != pressed:
            self._button_a = pressed
            self.buttonAOnChanged.emit()
        elif which == "b" and self._button_b != pressed:
            self._button_b = pressed
            self.buttonBOnChanged.emit()

    @Slot()
    def startVoice(self) -> None:
        if self._listening or self._busy:
            return
        self._listening = True
        self.listeningChanged.emit()

        self._voice_thread = VoiceThread(self._locale)
        self._voice_thread.transcribed.connect(self._on_voice_text)
        self._voice_thread.failed.connect(self._on_voice_failed)
        self._voice_thread.start()

    def _on_voice_text(self, text: str) -> None:
        self._listening = False
        self.listeningChanged.emit()
        self.voiceTextReady.emit(text)

    def _on_voice_failed(self, error: str) -> None:
        self._listening = False
        self.listeningChanged.emit()
        self._chat.append("system", error)

    # ---- Internal handlers ----

    def _set_busy(self, b: bool) -> None:
        if self._busy != b:
            self._busy = b
            self.busyChanged.emit()

    def _set_running(self, r: bool) -> None:
        if self._running != r:
            self._running = r
            self.deviceRunningChanged.emit()
            self.statusLabelChanged.emit()

    def _on_token(self, ai_row: int):
        accum: list[str] = []
        first = [True]

        def handler(chunk: str) -> None:
            accum.append(chunk)
            text = "".join(accum)
            if first[0]:
                first[0] = False
                self._chat.update(ai_row, text="✨ 寫程式中…")
            self._chat.update(ai_row, code=text)

        return handler

    def _on_generate_done(self, ai_row: int):
        def handler(raw_code: str) -> None:
            code = safety.autofix_imports(safety.strip_code_fences(raw_code))
            check = safety.check_code(code)
            log.debug("AI %d→%d chars; safety ok=%s matched=%r",
                      len(raw_code), len(code), check.ok, check.matched)
            if not check.ok:
                msg = check.reason_zh if self._locale == "zh-TW" else check.reason_en
                self._chat.update(ai_row, text=msg, code=code)
                self._set_busy(False)
                return

            self._chat.update(
                ai_row,
                text="✨ 寫好程式囉，現在跑給你看～" if self._locale == "zh-TW" else "✨ Code ready — running it now!",
                code=code,
            )
            self._launch_run(code)

        return handler

    def _on_generate_failed(self, ai_row: int):
        def handler(zh: str, en: str) -> None:
            msg = zh if self._locale == "zh-TW" else en
            self._chat.update(ai_row, text=msg, code="")
            self._set_busy(False)

        return handler

    def _launch_run(self, code: str) -> None:
        # Write code to a temp file.
        tmp = Path(tempfile.gettempdir()) / "esp32_tutor_run.py"
        tmp.write_text(code, encoding="utf-8")

        # Reset board state for the new run; emit every notify so QML resets too.
        self._led_red = self._led_yellow = self._led_green = False
        self._buzzer_on = self._relay_on = False
        self._np_colors = ["#1F2937", "#1F2937", "#1F2937"]
        self._oled_framebuffer = []
        self._oled_lines = []
        for sig in (
            self.ledRedOnChanged, self.ledYellowOnChanged, self.ledGreenOnChanged,
            self.buzzerOnChanged, self.relayOnChanged,
            self.np0ColorChanged, self.np1ColorChanged, self.np2ColorChanged,
            self.oledLinesChanged,
        ):
            sig.emit()

        port = None if self._mock else self._selected_port
        self._set_running(True)
        self._run_thread = RunThread(self._device, tmp, port, self._locale)
        self._run_thread.boardEvent.connect(self._on_board_event)
        self._run_thread.done.connect(self._on_run_done)
        self._run_thread.failed.connect(self._on_run_failed)
        self._run_thread.start()

    def _on_board_event(self, key: str, state: str) -> None:
        if key == "oled":
            self._handle_oled_event(state)
        elif state in ("on", "off"):
            self._set_led_state(key, state == "on")
        elif key.startswith("neopixel_"):
            self._set_neopixel(key, state)
        # "read" / other states are no-ops in the simplified board

    def _handle_oled_event(self, state: str) -> None:
        # fill(0)→ clears framebuffer in memory; show() is what pushes to display.
        if state == "clear":
            self._oled_framebuffer = []
        elif state.startswith("text|"):
            _, _x, _y, value = state.split("|", 3)
            self._oled_framebuffer.append(value)
            self._oled_framebuffer = self._oled_framebuffer[-8:]   # 128x64 fits ~8 lines
        elif state == "show":
            # Empty show() leaves previous display alone — so a quick
            # `fill(0); show()` doesn't make text disappear.
            if self._oled_framebuffer:
                self._oled_lines = list(self._oled_framebuffer)
                self.oledLinesChanged.emit()

    # key → (instance attr, change-signal getter)
    @property
    def _led_signals(self):
        return {
            "led_red":    ("_led_red",    self.ledRedOnChanged),
            "led_yellow": ("_led_yellow", self.ledYellowOnChanged),
            "led_green":  ("_led_green",  self.ledGreenOnChanged),
            "buzzer":     ("_buzzer_on",  self.buzzerOnChanged),
            "relay":      ("_relay_on",   self.relayOnChanged),
        }

    def _set_led_state(self, key: str, on: bool) -> None:
        entry = self._led_signals.get(key)
        if not entry:
            return
        attr, sig = entry
        if getattr(self, attr) == on:
            return
        setattr(self, attr, on)
        sig.emit()

    def _set_neopixel(self, key: str, color: str) -> None:
        try:
            idx = int(key.split("_", 1)[1])
        except (IndexError, ValueError):
            return
        if not 0 <= idx < 3 or self._np_colors[idx] == color:
            return
        self._np_colors[idx] = color
        (self.np0ColorChanged, self.np1ColorChanged, self.np2ColorChanged)[idx].emit()

    def _on_run_done(self, friendly: str, raw: str) -> None:
        self._chat.append("ai", friendly)
        self._set_running(False)
        self._set_busy(False)

    def _on_run_failed(self, err: str) -> None:
        self._chat.append("system", f"⚠️ 執行失敗：{err}")
        self._set_running(False)
        self._set_busy(False)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(argv: Optional[list[str]] = None) -> int:
    argv = argv if argv is not None else sys.argv
    mock = "--mock" in argv

    from PySide6.QtGui import QGuiApplication  # type: ignore
    from PySide6.QtQml import QQmlApplicationEngine  # type: ignore

    app = QGuiApplication(argv)
    app.setApplicationName("ESP32 AIOT Tutor")

    bridge = Bridge(mock=mock)

    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("bridge", bridge)

    qml_dir = Path(__file__).resolve().parent / "qml"
    engine.addImportPath(str(qml_dir))
    engine.load(str(qml_dir / "main.qml"))

    if not engine.rootObjects():
        return 1

    return app.exec()
