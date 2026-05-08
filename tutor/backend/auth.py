"""Auth: load credentials from .env and pick which AI provider to use.

The .env file is the single source of truth for which provider runs.
Priority order when multiple are set: Anthropic > OpenAI > Gemini.
OAuth flow lives here too but is M2 work; for M1 just the .env loader.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

ProviderName = Literal["anthropic", "openai", "gemini", "none"]


@dataclass(frozen=True)
class ProviderConfig:
    name: ProviderName
    api_key: str = ""
    model: str = ""
    base_url: str = ""           # for OpenAI-compatible endpoints
    oauth_token: str = ""
    oauth_refresh: str = ""

    @property
    def is_configured(self) -> bool:
        return self.name != "none" and (bool(self.api_key) or bool(self.oauth_token))


_DOTENV_LOADED = False


def _ensure_dotenv() -> None:
    """Load tutor/.env exactly once."""
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    # tutor/backend/auth.py -> tutor/.. -> repo root
    repo_root = Path(__file__).resolve().parent.parent.parent
    env_path = repo_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    _DOTENV_LOADED = True


def reload_dotenv() -> None:
    """Force a reload of .env (e.g. after the user edits it)."""
    global _DOTENV_LOADED
    _DOTENV_LOADED = False
    _ensure_dotenv()


def detect_provider() -> ProviderConfig:
    """Pick the first configured provider in priority order."""
    _ensure_dotenv()

    anth_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    anth_oauth = os.getenv("ANTHROPIC_OAUTH_TOKEN", "").strip()
    if anth_key or anth_oauth:
        return ProviderConfig(
            name="anthropic",
            api_key=anth_key,
            oauth_token=anth_oauth,
            oauth_refresh=os.getenv("ANTHROPIC_OAUTH_REFRESH", "").strip(),
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6").strip(),
        )

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        return ProviderConfig(
            name="openai",
            api_key=openai_key,
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
            base_url=os.getenv("OPENAI_BASE_URL", "").strip(),
        )

    google_key = os.getenv("GOOGLE_API_KEY", "").strip()
    if google_key:
        return ProviderConfig(
            name="gemini",
            api_key=google_key,
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        )

    return ProviderConfig(name="none")


def is_mock_mode() -> bool:
    _ensure_dotenv()
    return os.getenv("MOCK_DEVICE", "").strip() in {"1", "true", "yes"}


def get_locale() -> Literal["zh-TW", "en"]:
    _ensure_dotenv()
    val = os.getenv("TUTOR_LOCALE", "zh-TW").strip()
    return "en" if val.lower().startswith("en") else "zh-TW"
