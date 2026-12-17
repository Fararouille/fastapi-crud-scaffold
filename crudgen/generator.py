"""Render and write the generated FastAPI CRUD slice."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from . import __version__
from .errors import CrudgenError
from .fields import Field, Model
from .naming import pluralize, snake_case


# --------------------------------------------------------------------------
# Small rendering helpers
# --------------------------------------------------------------------------


def _field_line(field: Field, force_optional: bool = False) -> str:
    """Render one class attribute line for a schema model."""
    annotation = field.annotation
    if force_optional or not field.required:
        return f"{field.name}: Optional[{annotation}] = None"
    return f"{field.name}: {annotation}"


def _sample_value(field_type: str) -> object:
    """A plausible JSON sample value for a field type (used in READMEs)."""
    if field_type == "str":
        return "sample"
    if field_type == "int":
        return 1
    if field_type == "float":
        return 9.99
    if field_type == "bool":
        return True
    return "2026-01-01T00:00:00"  # datetime


def _paths(model: Model) -> Dict[str, str]:
    """Route paths for a model (collection and item)."""
    singular = snake_case(model.name)
    base = model.prefix.rstrip("/")
    return {
        "singular": singular,
        "plural": pluralize(singular),
        "var": f"{singular}_id",
        "list": base or "/",
        "item": f"{base}/{{{singular}_id}}",
    }


# --------------------------------------------------------------------------
# File renderers
# --------------------------------------------------------------------------


def render_init(model: Model) -> str:
    """Render the generated package ``__init__.py``."""
    lines = [
        f'"""Generated FastAPI CRUD slice for ``{model.name}``.',
        "",
        f"Produced by crudgen {__version__}.",
        '"""',
        "",
    ]
    return "\n".join(lines)


def render_schemas(model: Model) -> str:
    """Render ``schemas.py``: Pydantic v2 Create / Update / Read models."""
    cls = model.name
    needs_datetime = any(field.type == "datetime" for field in model.fields)

    lines = [
        f'"""Pydantic v2 schemas for the ``{cls}`` resource.',
        "",
        f"Produced by crudgen {__version__}.",
        '"""',
        "",
    ]
    if needs_datetime:
        lines.append("from datetime import datetime")
    lines += [
        "from typing import Optional",
        "",
        "from pydantic import BaseModel",
        "",
        "",
        f"class {cls}Create(BaseModel):",
        f'    """Payload used to create a new ``{cls}``.',
        "",
        "    Fields flagged optional default to ``None`` when omitted.",
        '    """',
        "",
    ]
    for field in model.fields:
        lines.append("    " + _field_line(field))

    lines += [
        "",
        "",
        f"class {cls}Update(BaseModel):",
        f'    """Partial payload used to update an existing ``{cls}``.',
        "",
        "    Only the keys you send are applied to the stored item.",
        '    """',
        "",
    ]
    for field in model.fields:
        lines.append("    " + _field_line(field, force_optional=True))

    lines += [
        "",
        "",
        f"class {cls}Read(BaseModel):",
        f'    """A ``{cls}`` as returned by the API."""',
        "",
        "    id: int",
    ]
    for field in model.fields:
        lines.append("    " + _field_line(field))
    lines.append("")
    return "\n".join(lines)


def render_routes(model: Model) -> str:
    """Render ``routes.py``: FastAPI APIRouter with an in-memory store."""
    cls = model.name
    paths = _paths(model)
    singular = paths["singular"]
    plural = paths["plural"]
    var = paths["var"]
    detail = f"{cls} not found"

    lines = [
        f'"""FastAPI routes for the ``{cls}`` resource.',
        "",
        "The store is a plain in-memory dict, so the generated app runs",
        "standalone with zero database setup.",
        "",
        f"Produced by crudgen {__version__}.",
        '"""',
        "",
        "from typing import Dict, List",
        "",
        "from fastapi import APIRouter, HTTPException",
        "",
        f"from .schemas import {cls}Create, {cls}Read, {cls}Update",
        "",
        "router = APIRouter()",
        "",
        f"_store: Dict[int, {cls}Read] = {{}}",
        "_next_id = 0",
        "",
        "",
        f'@router.get("{paths["list"]}", response_model=List[{cls}Read], '
        f'summary="List {plural}")',
        f"def list_{plural}() -> List[{cls}Read]:",
        f'    """Return every stored ``{cls}``."""',
        "    return list(_store.values())",
        "",
        "",
        f'@router.get("{paths["item"]}", response_model={cls}Read, '
        f'summary="Get a {singular}")',
        f"def get_{singular}({var}: int) -> {cls}Read:",
        f'    """Fetch one ``{cls}`` by id (404 if missing)."""',
        f"    item = _store.get({var})",
        "    if item is None:",
        f'        raise HTTPException(status_code=404, detail="{detail}")',
        "    return item",
        "",
        "",
        f'@router.post("{paths["list"]}", response_model={cls}Read, '
        f'status_code=201, summary="Create a {singular}")',
        f"def create_{singular}(payload: {cls}Create) -> {cls}Read:",
        f'    """Create a new ``{cls}`` and store it in memory."""',
        "    global _next_id",
        "    _next_id += 1",
        f"    item = {cls}Read(id=_next_id, **payload.model_dump())",
        "    _store[_next_id] = item",
        "    return item",
        "",
        "",
        f'@router.put("{paths["item"]}", response_model={cls}Read, '
        f'summary="Update a {singular}")',
        f"def update_{singular}({var}: int, payload: {cls}Update) -> {cls}Read:",
        f'    """Apply a partial update to an existing ``{cls}``."""',
        f"    item = _store.get({var})",
        "    if item is None:",
        f'        raise HTTPException(status_code=404, detail="{detail}")',
        "    merged = item.model_dump()",
        "    merged.update(payload.model_dump(exclude_unset=True))",
        f"    updated = {cls}Read(**merged)",
        f"    _store[{var}] = updated",
        "    return updated",
        "",
        "",
        f'@router.delete("{paths["item"]}", status_code=204, '
        f'summary="Delete a {singular}")',
        f"def delete_{singular}({var}: int) -> None:",
        f'    """Delete a ``{cls}`` from the store."""',
        f"    if {var} not in _store:",
        f'        raise HTTPException(status_code=404, detail="{detail}")',
        f"    del _store[{var}]",
        "",
    ]
    return "\n".join(lines)


def render_main(model: Model, package: str) -> str:
    """Render ``main.py``: the tiny FastAPI app."""
    cls = model.name
    lines = [
        f'"""FastAPI application mounting the ``{cls}`` router.',
        "",
        "Run it from the parent directory of this package:",
        "",
        f"    uvicorn {package}.main:app --reload",
        "",
        "or:",
        "",
        f"    python -m {package}.main",
        "",
        f"Produced by crudgen {__version__}.",
        '"""',
        "",
        "from fastapi import FastAPI",
        "",
        "from .routes import router",
        "",
        f'app = FastAPI(title="{cls} API", version="0.1.0")',
        "app.include_router(router)",
        "",
        "",
        'if __name__ == "__main__":',
        "    import uvicorn",
        "",
        '    uvicorn.run(app, host="127.0.0.1", port=8000)',
        "",
    ]
    return "\n".join(lines)


def render_readme(model: Model, package: str) -> str:
    """Render the README shipped inside the generated package."""
    cls = model.name
    paths = _paths(model)

    rows = []
    for field in model.fields:
        if field.required:
            annotation = field.annotation
            required = "yes"
        else:
            annotation = f"Optional[{field.annotation}]"
            required = "no"
        rows.append(f"| `{field.name}` | `{annotation}` | {required} |")
    field_rows = "\n".join(rows)

    sample = {
        field.name: _sample_value(field.type)
        for field in model.fields
        if field.required
    }
    payload = json.dumps(sample)

    return f"""# {cls} API

Generated by **crudgen** {__version__} — a FastAPI CRUD slice for the
`{cls}` model. It runs standalone: the store is an in-memory dict, so
there is **no database setup**.

## Files

| File | Purpose |
|------|---------|
| `schemas.py` | Pydantic v2 `{cls}Create`, `{cls}Update` and `{cls}Read` schemas |
| `routes.py` | FastAPI `APIRouter` with list / get / create / update / delete |
| `main.py` | Minimal FastAPI app that mounts the router |

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `{paths["list"]}` | List all {paths["plural"]} |
| GET | `{paths["item"]}` | Get a single {paths["singular"]} |
| POST | `{paths["list"]}` | Create a {paths["singular"]} (returns `201`) |
| PUT | `{paths["item"]}` | Partial update of a {paths["singular"]} |
| DELETE | `{paths["item"]}` | Delete a {paths["singular"]} (returns `204`) |

## Fields

| Field | Type | Required |
|-------|------|----------|
| `id` | `int` | auto-assigned |
{field_rows}

## Run

Install the stack (once), then start the server **from the parent
directory of this package**:

```bash
pip install fastapi uvicorn pydantic
uvicorn {package}.main:app --reload
# or: python -m {package}.main
```

## Try it

```bash
curl -s -X POST http://127.0.0.1:8000{paths["list"]} -H "Content-Type: application/json" -d '{payload}'
curl -s http://127.0.0.1:8000{paths["list"]}
```

> The store is in-memory: every restart wipes it. Swap `routes.py` for a
> database-backed implementation when you are ready.
"""


# --------------------------------------------------------------------------
# Writing files
# --------------------------------------------------------------------------


def generate(model: Model, out_dir: str, force: bool = False) -> List[Path]:
    """Write the generated slice for ``model`` into ``out_dir``.

    Returns the list of written paths. Existing files are refused unless
    ``force`` is true.
    """
    out = Path(out_dir)
    if out.exists() and not out.is_dir():
        raise CrudgenError(f"output path exists and is not a directory: {out}")

    package = out.resolve().name
    files: Dict[str, str] = {
        "__init__.py": render_init(model),
        "schemas.py": render_schemas(model),
        "routes.py": render_routes(model),
        "main.py": render_main(model, package),
        "README.md": render_readme(model, package),
    }

    existing = [name for name in files if (out / name).exists()]
    if existing and not force:
        raise CrudgenError(
            "refusing to overwrite existing file(s): "
            + ", ".join(existing)
            + " (use --force to overwrite)"
        )

    out.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    for name, content in files.items():
        path = out / name
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        written.append(path)
    return written
