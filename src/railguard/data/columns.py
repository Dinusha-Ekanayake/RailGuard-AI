"""Match undocumented or varying CSV headers to canonical column names by alias."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from railguard.data.errors import SchemaValidationError


def normalise(name: str) -> str:
    """Lower-case letters and digits only, so ``Total Damage ($)`` becomes ``totaldamage``."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


@dataclass(frozen=True)
class ColumnMap:
    """Canonical name -> source column, plus the source columns nothing mapped to."""

    mapping: dict[str, str]
    unmapped: tuple[str, ...]


def resolve_aliases(
    header: Iterable[str],
    aliases: Mapping[str, tuple[str, ...]],
    required: Iterable[str] = (),
    overrides: Mapping[str, str] | None = None,
) -> ColumnMap:
    """Map source columns to canonical names; ``overrides`` (canonical -> source) win.

    Aliases are compared after :func:`normalise`. A source column is used at most once, in
    the order the canonical names appear in ``aliases``. Raises
    :class:`SchemaValidationError` for an unknown or dangling override or a missing
    required column.
    """
    columns = list(header)
    overrides = dict(overrides or {})
    for canonical, source in overrides.items():
        if canonical not in aliases:
            raise SchemaValidationError(canonical, "unknown canonical column in override")
        if source not in columns:
            raise SchemaValidationError(source, "override refers to a missing source column")
    by_norm: dict[str, str] = {}
    for col in columns:
        by_norm.setdefault(normalise(col), col)
    mapping = dict(overrides)
    used = set(mapping.values())
    for canonical, names in aliases.items():
        if canonical in mapping:
            continue
        for alias in names:
            found = by_norm.get(alias)
            if found is not None and found not in used:
                mapping[canonical] = found
                used.add(found)
                break
    for name in required:
        if name not in mapping:
            raise SchemaValidationError(name, "required column not found; add an override")
    return ColumnMap(mapping=mapping, unmapped=tuple(c for c in columns if c not in used))
