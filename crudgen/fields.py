"""Field and model definitions plus field-list parsing for crudgen."""

from __future__ import annotations

import keyword
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .errors import CrudgenError

#: Accepted field types mapped to the canonical annotation rendered into code.
TYPE_MAP: Dict[str, str] = {
    "str": "str",
    "string": "str",
    "int": "int",
    "integer": "int",
    "float": "float",
    "double": "float",
    "bool": "bool",
    "boolean": "bool",
    "datetime": "datetime",
}

#: Canonical field types advertised to users.
SUPPORTED_TYPES: Tuple[str, ...] = ("str", "int", "float", "bool", "datetime")

#: Names the generated code reserves for itself.
RESERVED_NAMES: frozenset = frozenset({"id"})


@dataclass(frozen=True)
class Field:
    """A single model field."""

    name: str
    type: str  # one of SUPPORTED_TYPES
    required: bool = True

    @property
    def annotation(self) -> str:
        """Pydantic/Python annotation for this field."""
        return "datetime" if self.type == "datetime" else self.type


@dataclass(frozen=True)
class Model:
    """A model to scaffold: name, URL prefix and its fields."""

    name: str
    prefix: str
    fields: Tuple[Field, ...]


def validate_identifier(value: str, what: str) -> str:
    """Validate that ``value`` is a usable Python identifier."""
    cleaned = value.strip()
    if not cleaned:
        raise CrudgenError(f"{what} must not be empty")
    if not cleaned.isidentifier() or keyword.iskeyword(cleaned):
        raise CrudgenError(f"{what} {value!r} is not a valid Python identifier")
    return cleaned


def normalize_type(raw: str) -> str:
    """Map a user supplied type name to a canonical type."""
    key = raw.strip().lower()
    if key not in TYPE_MAP:
        supported = ", ".join(SUPPORTED_TYPES)
        raise CrudgenError(f"unsupported field type {raw!r} (supported: {supported})")
    return TYPE_MAP[key]


def parse_field(item: str) -> Field:
    """Parse a single ``name:type`` entry."""
    parts = item.split(":")
    if len(parts) != 2:
        raise CrudgenError(f"invalid field {item!r}: expected 'name:type'")
    name = validate_identifier(parts[0], "field name")
    ftype = normalize_type(parts[1])
    if name in RESERVED_NAMES:
        raise CrudgenError(f"field name {name!r} is reserved")
    return Field(name=name, type=ftype)


def check_required_names(fields: Sequence[Field], required: Iterable[str]) -> Set[str]:
    """Validate a list of required field names against ``fields``."""
    known = {field.name for field in fields}
    cleaned: Set[str] = set()
    for name in required:
        stripped = name.strip()
        if not stripped:
            raise CrudgenError(
                "required fields must be a comma-separated list of field names"
            )
        if stripped not in known:
            known_list = ", ".join(sorted(known))
            raise CrudgenError(
                f"required field {stripped!r} is not part of the model "
                f"(known fields: {known_list})"
            )
        cleaned.add(stripped)
    return cleaned


def parse_fields(spec: str, required: Optional[Sequence[str]] = None) -> List[Field]:
    """Parse a comma separated ``name:type`` field list.

    When ``required`` is given, only those fields stay required and the
    rest become optional.
    """
    if spec is None or not spec.strip():
        raise CrudgenError('no fields given: use --fields "name:str,price:float"')
    fields: List[Field] = []
    seen: Set[str] = set()
    for entry in spec.split(","):
        if not entry.strip():
            raise CrudgenError(
                f"invalid field list {spec!r}: empty entry (check for stray commas)"
            )
        field = parse_field(entry)
        if field.name in seen:
            raise CrudgenError(f"duplicate field name {field.name!r}")
        seen.add(field.name)
        fields.append(field)
    if required is not None:
        required_set = check_required_names(fields, required)
        fields = [
            Field(field.name, field.type, field.name in required_set)
            for field in fields
        ]
    return fields
