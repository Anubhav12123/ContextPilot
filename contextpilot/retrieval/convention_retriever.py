"""Specialized retriever for "how should I name/handle/log/test this?"
queries — returns the extracted Convention rules (with real supporting
examples) instead of raw code chunks.
"""

from __future__ import annotations

import re

from contextpilot.storage.sqlite_store import SQLiteStore
from contextpilot.types import Convention, ConventionCategory

_CATEGORY_HINTS: dict[ConventionCategory, re.Pattern] = {
    ConventionCategory.NAMING: re.compile(r"\bname|naming|call(ed)?\b", re.IGNORECASE),
    ConventionCategory.ERROR_HANDLING: re.compile(r"\berror|except|exception|fail(ure)?\b", re.IGNORECASE),
    ConventionCategory.LOGGING: re.compile(r"\blog(ging)?\b", re.IGNORECASE),
    ConventionCategory.TESTING: re.compile(r"\btest(ing)?|assert\b", re.IGNORECASE),
}


def infer_category(query: str) -> ConventionCategory | None:
    for category, pattern in _CATEGORY_HINTS.items():
        if pattern.search(query):
            return category
    return None


class ConventionRetriever:
    def __init__(self, store: SQLiteStore):
        self.store = store

    def retrieve(self, query: str, language: str | None = None) -> list[Convention]:
        category = infer_category(query)
        return self.store.get_conventions(language=language, category=category.value if category else None)
