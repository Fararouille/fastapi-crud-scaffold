"""Naming helpers: snake_case, pluralisation and default URL prefixes."""

from __future__ import annotations

import re


def snake_case(name: str) -> str:
    """Convert ``OrderItem`` to ``order_item``."""
    with_underscores = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    return with_underscores.lower()


def pluralize(word: str) -> str:
    """Naive English pluralisation (``product`` -> ``products``)."""
    if word.endswith(("s", "x", "z", "ch", "sh")):
        return word + "es"
    if word.endswith("y") and len(word) > 1 and word[-2] not in "aeiou":
        return word[:-1] + "ies"
    return word + "s"


def default_prefix(model_name: str) -> str:
    """Default URL prefix for a model: ``Product`` -> ``/products``."""
    return "/" + pluralize(snake_case(model_name))


def normalize_prefix(prefix: str) -> str:
    """Ensure a prefix starts with ``/`` and has no trailing slash."""
    cleaned = prefix.strip()
    if not cleaned.startswith("/"):
        cleaned = "/" + cleaned
    return cleaned.rstrip("/") or "/"
