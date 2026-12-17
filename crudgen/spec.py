"""JSON spec loading and model construction for crudgen."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .errors import CrudgenError
from .fields import (
    Field,
    Model,
    check_required_names,
    normalize_type,
    parse_field,
    validate_identifier,
)
from .naming import default_prefix, normalize_prefix

#: File name used by ``crudgen init``.
SPEC_FILENAME = "crudgen.spec.json"

#: Keys accepted at the top level of a spec document.
_TOP_LEVEL_KEYS = frozenset({"name", "prefix", "required", "fields"})

#: Keys accepted inside a field object.
_FIELD_KEYS = frozenset({"name", "type", "required"})


def load_spec(path: str) -> Dict[str, Any]:
    """Read and parse a JSON spec file."""
    spec_path = Path(path)
    if not spec_path.is_file():
        raise CrudgenError(f"spec file not found: {spec_path}")
    try:
        data = json.loads(spec_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CrudgenError(f"invalid JSON in {spec_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CrudgenError(f"spec root in {spec_path} must be a JSON object")
    return data


def model_from_spec(
    data: Dict[str, Any],
    cli_required: Optional[Sequence[str]] = None,
    prefix_override: Optional[str] = None,
) -> Model:
    """Build a :class:`Model` from a parsed spec document.

    Requiredness precedence (highest first): ``--required`` CLI flag,
    per-field ``required`` key, spec-level ``required`` array, default
    (required).
    """
    if not isinstance(data, dict):
        raise CrudgenError("spec root must be a JSON object")

    unknown = sorted(set(data) - _TOP_LEVEL_KEYS)
    if unknown:
        raise CrudgenError(
            "unknown top-level spec key(s): "
            + ", ".join(unknown)
            + " (accepted: name, prefix, required, fields)"
        )

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise CrudgenError("spec is missing a 'name' string")
    name = validate_identifier(name, "model name")

    raw_fields = data.get("fields")
    if not isinstance(raw_fields, list) or not raw_fields:
        raise CrudgenError("spec must contain a non-empty 'fields' array")

    parsed: List[Tuple[Field, Optional[bool]]] = []
    seen: Set[str] = set()
    for index, entry in enumerate(raw_fields):
        explicit: Optional[bool] = None
        if isinstance(entry, str):
            field = parse_field(entry)
        elif isinstance(entry, dict):
            extra = sorted(set(entry) - _FIELD_KEYS)
            if extra:
                raise CrudgenError(
                    f"field #{index}: unknown key(s): "
                    + ", ".join(extra)
                    + " (accepted: name, type, required)"
                )
            if "name" not in entry or "type" not in entry:
                raise CrudgenError(f"field #{index} needs both 'name' and 'type'")
            field_name = validate_identifier(str(entry["name"]), f"field #{index} name")
            field_type = normalize_type(str(entry["type"]))
            if field_name == "id":
                raise CrudgenError("field name 'id' is reserved")
            explicit = entry.get("required")
            if explicit is not None and not isinstance(explicit, bool):
                raise CrudgenError(
                    f"field #{index} ({field_name}): 'required' must be true or false"
                )
            field = Field(name=field_name, type=field_type)
        else:
            raise CrudgenError(
                f"field #{index} must be a string like \"name:str\" "
                "or an object with 'name' and 'type'"
            )
        if field.name in seen:
            raise CrudgenError(f"duplicate field name {field.name!r}")
        seen.add(field.name)
        parsed.append((field, explicit))

    spec_required = data.get("required")
    spec_set: Optional[Set[str]] = None
    if spec_required is not None:
        if not isinstance(spec_required, list) or not all(
            isinstance(item, str) for item in spec_required
        ):
            raise CrudgenError("'required' must be an array of field names")
        base = [field for field, _ in parsed]
        spec_set = check_required_names(base, spec_required)

    cli_set: Optional[Set[str]] = None
    if cli_required is not None:
        base = [field for field, _ in parsed]
        cli_set = check_required_names(base, cli_required)

    fields: List[Field] = []
    for field, explicit in parsed:
        if cli_set is not None:
            required = field.name in cli_set
        elif explicit is not None:
            required = explicit
        elif spec_set is not None:
            required = field.name in spec_set
        else:
            required = True
        fields.append(Field(field.name, field.type, required))

    prefix = _resolve_prefix(data, name, prefix_override)
    return Model(name=name, prefix=prefix, fields=tuple(fields))


def _resolve_prefix(
    data: Dict[str, Any], name: str, prefix_override: Optional[str]
) -> str:
    """Pick the URL prefix: CLI override, then spec, then derived default."""
    raw = prefix_override
    if raw is None:
        raw = data.get("prefix")
    if raw is None:
        return default_prefix(name)
    if not isinstance(raw, str) or not raw.strip():
        raise CrudgenError("'prefix' must be a non-empty string")
    return normalize_prefix(raw)


def starter_spec() -> str:
    """Return the starter spec written by ``crudgen init``."""
    spec: Dict[str, Any] = {
        "name": "Product",
        "prefix": "/products",
        "fields": [
            {"name": "name", "type": "str"},
            {"name": "price", "type": "float"},
            {"name": "in_stock", "type": "bool", "required": False},
            {"name": "released_at", "type": "datetime", "required": False},
        ],
    }
    return json.dumps(spec, indent=2) + "\n"
