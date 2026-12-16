"""Forgiving name lookup so callers can write "Hi Jump Kick", "hi-jump-kick" or "Calcinvolo"."""

from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Generic, TypeVar

T = TypeVar("T")


class InvalidRequest(ValueError):
    """The request cannot be fulfilled; the message is meant for the caller."""


class LookupFailed(InvalidRequest):
    """The name matches nothing; the message suggests alternatives."""


def _compact(value: str) -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", ascii_value.lower())


class NameIndex(Generic[T]):
    def __init__(self, kind: str) -> None:
        self.kind = kind
        self._entries: dict[str, tuple[str, T]] = {}

    def add(self, name: str | None, value: T) -> None:
        """Earlier additions win, so register canonical names before aliases."""
        if name and (key := _compact(name)):
            self._entries.setdefault(key, (name, value))

    def find(self, name: str) -> T:
        key = _compact(name)
        if key in self._entries:
            return self._entries[key][1]
        close = difflib.get_close_matches(key, self._entries, n=3, cutoff=0.6)
        hint = ", ".join(self._entries[match][0] for match in close)
        message = f"Unknown {self.kind} '{name}'."
        raise LookupFailed(f"{message} Did you mean: {hint}?" if hint else message)
