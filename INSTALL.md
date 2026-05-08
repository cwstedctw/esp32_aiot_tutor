# INSTALL — Agent-Executable Setup Guide

> This file is written for a **code agent** (Claude Code, Codex, etc.) to read and execute step-by-step. Each step has: an exact command, expected success signal, failure branch, and an idempotency note. Run steps in order — do not skip. Stop the run if a step's failure branch says "STOP". Continue past warnings.

## Context the agent should load first

- **Working directory**: `D:/Ted_data/calude code/esp32_aiot_tutor`
- **Sibling firmware repo** (read-only): `../esp32_11402AIOT`
- **Platform**: Windows 10 / 11. Use PowerShell for `.ps1` calls and the user's shell for `uv`/`python`.
- **Goal**: bring this project from clean clone to a working install on a teacher's PC, idempotently. End state = `pytest` green, `python -m tutor --mock` boots, `.env` has at least one provider key.

## Decision flags the agent should track

| Flag | Initial | Set when |
|---|---|---|
| `HAS_ESP32` | unknown | step 5 finishes (true=board detected, false=no board) |
| `HAS_PROVIDER` | unknown | step 4 finishes (true=key set, false=skipped) |
| `MODE` | unknown | step 6 (`mock` if `!HAS_ESP32 || !HAS_PROVIDER`, else `real`) |

The agent should print these at the end as a status block.

---

## Step 1 — Verify Python ≥ 3.11

**Run**:
```bash
python --version
```

**Success**: stdout contains `Python 3.11`, `Python 3.12`, or `Python 3.13`.

**On failure** (command not found OR version `< 3.11`):
1. Try `winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements`
2. Re-run `python --version`
3. If still failing → **STOP** and report: "Need Python 3.11+ installed manually from python.org/downloads".

**Idempotent**: yes (read-only check; install only when missing).

---

## Step 2 — Verify `uv` is installed

**Run**:
```bash
uv --version
```

**Success**: stdout starts with `uv ` (any version 0.4+).

**On failure** (command not found):
1. Run: `powershell -ExecutionPolicy Bypass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. Reload PATH: `$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"` (PowerShell) or open a new shell.
3. Re-run `uv --version`.
4. If still failing → **STOP** and report the install error.

**Idempotent**: yes.

---

## Step 3 — Sync Python dependencies

**Run** (from `D:/Ted_data/calude code/esp32_aiot_tutor`):
```bash
uv sync --extra dev
```

**Success**: exits 0. A `.venv` directory exists. `uv.lock` is up to date.

**On failure**:
1. Re-read the last 30 lines of error output.
2. If error mentions "PySide6" → check disk space (`Get-PSDrive C` in PS): need ≥ 1 GB free.
3. If error mentions network/SSL → re-run with `--no-cache` once.
4. If still failing → **STOP** and report the dependency that failed to install.

**Idempotent**: yes (no-op if already in sync).

**Verify**:
```bash
uv run python -c "import PySide6, anthropic, openai; from google import genai; print('deps OK')"
```
Expect `deps OK` on stdout.

---

## Step 4 — Configure `.env` (at least one AI provider)

**Pre-check**: does `.env` already exist with a non-empty key?

```bash
uv run python -c "from tutor.backend.auth import detect_provider; cfg = detect_provider(); print('configured' if cfg.is_configured else 'not_configured', cfg.name)"
```

**Decision branch**:

- **If output starts with `configured`** → set `HAS_PROVIDER=true`, **skip the rest of this step**.

- **If output is `not_configured`**:
  1. Copy template: `Copy-Item .env.example .env -Force` (PowerShell) or `cp .env.example .env`.
  2. The agent should ASK the user (do not invent keys) which provider to use and prompt for the key. Acceptable formats: prompt for `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `GOOGLE_API_KEY`.
  3. Write the user's key into `.env` using the Edit tool (replace the `=` line for the chosen provider).
  4. **Important**: never commit `.env`; it is in `.gitignore`.
  5. Set `HAS_PROVIDER=true` if a key was entered, else `HAS_PROVIDER=false` and continue (mock mode still works).

**Verify**:
```bash
uv run python -c "from tutor.backend.auth import detect_provider, reload_dotenv; reload_dotenv(); print(detect_provider().name)"
```
Expect `anthropic`, `openai`, or `gemini` if a key was set; `none` otherwise.

**Idempotent**: yes (skips if already configured).

---

## Step 5 — ESP32 driver + firmware (optional; mock works without)

**Pre-check**: does the sibling firmware repo exist?

```bash
Test-Path ../esp32_11402AIOT/tools/check_env.ps1
```
(PowerShell) or `test -f ../esp32_11402AIOT/tools/check_env.ps1` (bash).

**Decision branch**:

- **If false** → set `HAS_ESP32=false`, **skip rest of step**. Mock mode will be the default.

- **If true** → check whether the user wants the agent to run the device-side setup. The script downloads USB drivers and flashes MicroPython firmware; that's a non-trivial side effect — confirm with the user before running unless they've granted blanket permission.

  On confirmation:
  ```bash
  powershell -ExecutionPolicy Bypass -File ../esp32_11402AIOT/tools/check_env.ps1 -Fix
  ```

  **Success**: script exits 0 and reports a COM port found. Set `HAS_ESP32=true`.

  **On failure**: don't `STOP` — set `HAS_ESP32=false` and continue. Report what failed; the app still runs in mock mode.

**Verify** (regardless of branch):
```bash
uv run python -c "from tutor.backend.device import RealDevice; ports = RealDevice().list_ports(); print('esp32_count:', sum(1 for p in ports if p.is_esp32))"
```
Set `HAS_ESP32=true` iff `esp32_count >= 1`.

**Idempotent**: yes (driver/firmware install detects existing).

---

## Step 6 — Smoke-test the install

**Run**:
```bash
uv run pytest tests/test_workflow.py -q
```

**Success**: stdout ends with `29 passed` (or higher if tests are added). Exit 0.

**On failure**:
1. Re-run with `-v` to see which test failed.
2. If failure is in `test_provider_*` → likely env-var pollution. Re-run after `uv run python -c "from tutor.backend.auth import reload_dotenv; reload_dotenv()"`.
3. If failure is in `test_mock_runtime_*` → import path issue. Verify `pyproject.toml` `[tool.pytest.ini_options].pythonpath = ["."]`.
4. Anything else → **STOP** and report.

**Verify QML compiles** (catches typos before launch):
```bash
uv run python -c "
import sys
from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QQmlEngine, QQmlComponent
from pathlib import Path
app = QCoreApplication(sys.argv)
e = QQmlEngine()
e.addImportPath(str(Path('tutor/qml').resolve()))
c = QQmlComponent(e, str(Path('tutor/qml/main.qml').resolve()))
print('status:', c.status())
print('errors:', [err.toString() for err in c.errors()])
"
```
Expect `status: Status.Ready` and `errors: []`.

**Idempotent**: yes.

---

## Step 7 — First launch (verification)

**Decide `MODE`** based on flags:
- `MODE = real` if `HAS_ESP32 && HAS_PROVIDER`
- `MODE = mock` otherwise

**Mock launch** (always safe, no hardware needed):
```bash
$env:MOCK_DEVICE="1"; $env:QT_QPA_PLATFORM="offscreen"; uv run python -X utf8 -c "
import sys
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine
from pathlib import Path
from tutor.app import Bridge
app = QGuiApplication(sys.argv)
bridge = Bridge(mock=True)
engine = QQmlApplicationEngine()
engine.rootContext().setContextProperty('bridge', bridge)
qml_dir = Path('tutor/qml').resolve()
engine.addImportPath(str(qml_dir))
engine.load(str(qml_dir / 'main.qml'))
assert engine.rootObjects(), 'QML failed to load'
print('mock_mode:', bridge.mockMode)
print('rows:', bridge.chatModel.rowCount())
print('OK')
"
```

**Success**: stdout ends with `OK`. `mock_mode: True`. `rows >= 1`.

**Real launch** (only if `MODE=real`): the agent should NOT call `python -m tutor` directly — that opens a window the agent can't interact with. Instead, tell the user to double-click `start.bat` and report the result.

**On failure**: re-run Step 6 to narrow down. If QML fails to load → check `tutor/qml/qmldir` and Theme.qml exist.

**Idempotent**: yes (read-only health check).

---

## Final report block

After all steps, the agent should emit a status block like this:

```
=== ESP32 AIOT Tutor — install summary ===
Python:        3.x  ✅
uv:            0.x  ✅
Dependencies:  installed  ✅
Provider:      anthropic | openai | gemini | none
ESP32:         detected at COM3 | not detected
Smoke test:    29/29 passed
QML:           Ready
Mode:          real | mock
Next action:   double-click start.bat | edit .env to add a key
```

---

## Troubleshooting tree

| Symptom | First check | Fix |
|---|---|---|
| `uv sync` says "no Python 3.11+" | `uv python list` | `uv python install 3.12` |
| `pytest` fails on `test_provider_*` only | env vars from earlier shell | `reload_dotenv()` or open a fresh shell |
| QML error "Type X unavailable" | `tutor/qml/qmldir` registers it | check spelling, file exists, no syntax errors in component file |
| QML error "Property has already been assigned" | grouped vs. dotted property assignment | don't mix `font: x.font` with `font.bold: true` — pick one |
| `mpremote` not found at runtime | `uv sync` skipped or shadow Python | `uv sync` again, then `uv run mpremote --help` |
| ESP32 plugged in but no COM port | USB driver missing | re-run Step 5 (`check_env.ps1 -Fix`) |
| Anthropic 401 error | bad/expired key | re-edit `.env`, then `reload_dotenv()` and retest |
| `cp950` codec errors when printing emoji | Windows console encoding | always use `python -X utf8 ...` for sanity scripts |

---

## Notes for the agent

- **Never auto-commit** any change — `.env`, `setup.log`, and `.venv` are git-ignored; if the user is in a git repo and asks for a commit, exclude these.
- **Always confirm before running `check_env.ps1 -Fix`** — it modifies the device (firmware flash) and downloads driver installers. This is hard to reverse.
- **Don't print API keys** — when reading `.env` to verify provider, only print the provider name, never the key value.
- **Mock mode is your friend** — for any verification that doesn't strictly need real hardware, prefer `MOCK_DEVICE=1` so the agent doesn't depend on board state.
- **One step in progress at a time** — track each step's status (pending → running → done/failed) and emit a one-line update so the user can follow along.
- **If Step N fails, do not run Step N+1** unless the failure branch explicitly says "continue".
