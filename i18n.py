"""JSON translation catalogs for the launcher and its core library."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from . import get_translations, update_translations

logger = logging.getLogger("CoreLib")

SUPPORTED_LANGUAGES = ("en", "zh-TW")


def translate(key: str, /, **values: Any) -> str:
    """Translate a core message template before substituting runtime values."""
    text = get_translations().get(key)
    if not isinstance(text, str) or text == "<ORIGINAL>":
        text = key

    if values:
        try:
            return text.format(**values)
        except (AttributeError, IndexError, KeyError, ValueError):
            if text == key:
                raise
            return key.format(**values)
    return text


class TranslationManager(QObject):
    """Load JSON catalogs and notify widgets when the language changes."""

    language_changed = Signal(str)

    def __init__(self, catalog_dir: Path, language: str = "en", *, use_for_core: bool = False) -> None:
        super().__init__()
        self.catalog_dir = Path(catalog_dir)
        self._language = "en"
        self._catalog: dict[str, str] = {}
        self._mapping_catalog: dict[str, dict[str, str]] = {}
        self._use_for_core = use_for_core
        self.set_language(language, emit=False)

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: str, *, emit: bool = True) -> None:
        if language not in SUPPORTED_LANGUAGES:
            language = "en"

        catalog: dict[str, str] = {}
        mapping_catalog: dict[str, dict[str, str]] = {}
        path = self.catalog_dir / f"{language}.json"
        if path.is_file():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(raw, dict):
                    raw = {}
                catalog = {
                    str(key): str(value)
                    for key, value in raw.items()
                    if isinstance(value, str)
                }
                mapping_catalog = {
                    key: {code: text for code, text in value.items() if isinstance(text, str)}
                    for key, value in raw.items()
                    if isinstance(value, dict)
                }
            except (OSError, json.JSONDecodeError):
                # An invalid optional catalog must not prevent the launcher starting.
                catalog = {}

        changed = (language != self._language or catalog != self._catalog
                   or mapping_catalog != self._mapping_catalog)
        self._language = language
        self._catalog = catalog
        self._mapping_catalog = mapping_catalog
        if self._use_for_core:
            update_translations({**catalog, **mapping_catalog}, replace=True)
        if emit and changed:
            self.language_changed.emit(language)

    def translate(self, key: str, /, **values: Any) -> str:
        if key not in self._catalog:
            logger.warning(translate("Missing translation for key: %s"), key)

        text = self._catalog.get(key, key)

        if text == "<ORIGINAL>":
            text = key

        return text.format(**values) if values else text

    def translate_mapping(self, key: str) -> dict[str, str]:
        return self._mapping_catalog.get(key, {}).copy()

