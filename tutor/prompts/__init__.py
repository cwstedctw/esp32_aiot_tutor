"""Prompt assembly utilities."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from jinja2 import Template

from .few_shots import load_kit_pins, render_few_shots

_THIS = Path(__file__).resolve().parent


@lru_cache(maxsize=2)
def build_system_prompt(locale: str = "zh-TW") -> str:
    """Render system.<locale>.md with kit_pins inlined.

    Cached: prompt files don't change at runtime; cache the assembled string
    so we don't re-read 4 files + render Jinja on every AI request.
    """
    name = "system.zh-TW.md" if locale.startswith("zh") else "system.en.md"
    template_text = (_THIS / name).read_text(encoding="utf-8")
    rendered = Template(template_text).render(kit_pins=load_kit_pins())
    primer = (_THIS / "primer.md").read_text(encoding="utf-8")
    few_shots = render_few_shots(locale)
    return f"{rendered}\n\n# Primer\n{primer}\n\n# Few-shot examples\n{few_shots}"


__all__ = ["build_system_prompt", "load_kit_pins", "render_few_shots"]
