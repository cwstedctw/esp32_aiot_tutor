# ESP32 AIOT Tutor

國小 AIOT 課程用的 vibe-coding 桌面 App。小朋友打字 / 說話描述想做什麼，AI 自動寫 MicroPython 並在連接的 ESP32 (EZ Start Kit+) 上執行。

A vibe-coding desktop tutor for elementary-school AIOT class. Kids describe what they want; AI writes MicroPython and runs it on the connected ESP32.

## 給老師的快速開始 / Quick Start for Teachers

### 第一次安裝（First-time setup）

1. 雙擊 `setup.bat` — 全自動安裝 Python / uv / 所有套件 / USB 驅動 / ESP32 韌體。
2. 出現提示時，從以下任一服務取得 API Key 並貼上：
   - **Anthropic Claude**（推薦）：https://console.anthropic.com/
   - **OpenAI**：https://platform.openai.com/api-keys
   - **Google Gemini**：https://aistudio.google.com/apikey
3. 看到 `✅ 全部完成` 後按任意鍵啟動 App。

### 之後每次使用（Daily use）

雙擊 `start.bat`。

## 沒有 ESP32 也能跑（模擬模式）

把 `.env` 裡的 `MOCK_DEVICE=1` 註解打開，或啟動時加 `--mock`：

```
uv run python -m tutor --mock
```

## 開發者

```bash
uv sync
uv run pytest tests/
uv run python -m tutor
```

## 架構

詳見 `../esp32_11402AIOT/` 韌體 repo 與本專案 plan 文件。
