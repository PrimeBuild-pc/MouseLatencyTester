"""Translation layer.

Every language is a flat JSON file in :data:`LOCALES_DIR`.  Adding one means
dropping ``xx.json`` next to the others and adding a display name to
:data:`LANGUAGE_NAMES` -- no Python changes, no build step, no dependency.

Missing keys fall back to English and then to the key itself, so a partial or
outdated translation degrades instead of crashing.

Serial protocol tokens (TRIG, LAT, ARMED, REARM, CALIB_OK, BTN1:PRESS, ...) are
NEVER translated: they belong to the wire format, not to the interface.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
import locale
import os
from typing import Callable

log = logging.getLogger(__name__)

FALLBACK_LANGUAGE = "en"
LOCALES_DIR = Path(__file__).parent / "locales"

#: Display names are written in their own language, as users expect to see them.
LANGUAGE_NAMES = {
    "en": "English",
    "vi": "Tiếng Việt",
    "zh-TW": "繁體中文",
    "zh": "简体中文",
    "ru": "Русский",
    "fr": "Français",
    "de": "Deutsch",
    "he": "עברית",
    "ko": "한국어",
    "es": "Español",
    "ja": "日本語",
    "pl": "Polski",
    "pt-BR": "Português (Brasil)",
    "tr": "Türkçe",
    "ar": "العربية",
    "id": "Bahasa Indonesia",
    "it": "Italiano",
    "fa": "فارسی",
    "hu": "Magyar",
    "uk": "Українська",
}

RTL_LANGUAGES = frozenset({"he", "ar", "fa"})
#: Right-to-left embedding and its terminator.  Tk lays text out with a
#: left-to-right base direction; without them punctuation ends up on the wrong
#: side of a Hebrew or Arabic sentence.
BIDI_MARKS = "\u202a\u202b\u202c"
_RTL_CHARS = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")
# A number and its unit must not swap places inside right-to-left text.
_MEASURE = re.compile(r"(?<![A-Za-z0-9.,])\d+(?:[.,]\d+)*(?:[-\u2013]\d+)?"
                      r"\s?(?:ms|\u00b5s|kHz|Hz|MB)(?![A-Za-z])")


def match_language(tag: str) -> str:
    """Map a system locale tag (``zh_HK``, ``pt-PT``, ``iw_IL``) to a code."""
    parts = tag.split(".")[0].replace("_", "-").lower().split("-")
    language = {"iw": "he", "in": "id"}.get(parts[0], parts[0])
    if language == "zh":
        traditional = "hant" in parts or (
            "hans" not in parts and {"tw", "hk", "mo"} & set(parts))
        return "zh-TW" if traditional else "zh"
    if language == "pt":
        return "pt-BR"
    return language if language in LANGUAGE_NAMES else FALLBACK_LANGUAGE


def system_language() -> str:
    """The interface language of the operating system, or English."""
    tag = None
    try:
        import ctypes
        tag = locale.windows_locale.get(
            ctypes.windll.kernel32.GetUserDefaultUILanguage())
    except (AttributeError, OSError):       # not Windows
        pass
    tag = tag or next((os.environ[name] for name in
                       ("LC_ALL", "LC_MESSAGES", "LANG")
                       if os.environ.get(name)), "")
    return match_language(tag)


def _load_locales() -> dict[str, dict[str, str]]:
    tables: dict[str, dict[str, str]] = {}
    for path in sorted(LOCALES_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            log.warning("skipping locale %s: %s", path.name, exc)
            continue
        if isinstance(data, dict):
            tables[path.stem] = {k: str(v) for k, v in data.items()}
    if FALLBACK_LANGUAGE not in tables:
        raise RuntimeError(f"missing required locale {FALLBACK_LANGUAGE}.json")
    return tables


TRANSLATIONS: dict[str, dict[str, str]] = _load_locales()


class Translator:
    """Holds the active language and resolves keys."""

    def __init__(self, language: str = "en"):
        self._language = FALLBACK_LANGUAGE
        self._observers: list[Callable[[str], None]] = []
        self.language = language

    @property
    def language(self) -> str:
        return self._language

    @language.setter
    def language(self, value: str) -> None:
        self._language = value if value in TRANSLATIONS else FALLBACK_LANGUAGE

    def available(self) -> dict[str, str]:
        """``{code: display name}`` for every locale actually present."""
        return {code: LANGUAGE_NAMES.get(code, code) for code in sorted(TRANSLATIONS)}

    def subscribe(self, callback: Callable[[str], None]) -> None:
        """Register a callback fired when the language changes."""
        self._observers.append(callback)

    def set_language(self, value: str) -> None:
        previous = self._language
        self.language = value
        if self._language != previous:
            for callback in list(self._observers):
                callback(self._language)

    @property
    def is_rtl(self) -> bool:
        return self._language in RTL_LANGUAGES

    def __call__(self, key: str, **params: object) -> str:
        text = (TRANSLATIONS.get(self._language, {}).get(key)
                or TRANSLATIONS[FALLBACK_LANGUAGE].get(key)
                or key)
        if params:
            try:
                text = text.format(**params)
            except (KeyError, IndexError, ValueError):
                pass
        return self.line(text)

    def line(self, text: str) -> str:
        """Set the direction of a translated or composed string (RTL only)."""
        if not self.is_rtl:
            return text
        # Tk wraps without the embedding: the RLM keeps final punctuation in place.
        return "\n".join(
            "\u202b" + _MEASURE.sub("\u202a\\g<0>\u202c", line) + "\u200f\u202c"
            if _RTL_CHARS.search(line) else line
            for line in text.split("\n"))

    def ltr(self, value: object) -> str:
        """Keep a path, version or date left-to-right inside RTL text."""
        return f"\u202a{value}\u202c" if self.is_rtl else str(value)


#: Process-wide translator.  The app swaps its language from the settings tab.
translator = Translator()
t = translator
