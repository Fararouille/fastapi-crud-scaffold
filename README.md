# FastAPI CRUD Scaffold

> `crudgen` turns a one-line field definition (or a small JSON spec) into a ready-to-run FastAPI CRUD slice — Pydantic v2 schemas, an `APIRouter` with the five standard verbs, a minimal app entrypoint and a README — using nothing but the Python standard library.

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![CI](https://github.com/Fararouille/fastapi-crud-scaffold/actions/workflows/ci.yml/badge.svg)](https://github.com/Fararouille/fastapi-crud-scaffold/actions/workflows/ci.yml)

## Features

- **Zero dependencies** — pure Python standard library (`argparse`, `json`, `dataclasses`); the generated code is the only thing that needs FastAPI.
- **Two input modes** — inline `--fields` for quick work, JSON `--spec` for repeatable scaffolding.
- **Five field types** — `str`, `int`, `float`, `bool`, `datetime` (plus common aliases like `string` and `integer`).
- **Pydantic v2 schemas** — `Create`, `Update` (partial, via `exclude_unset`) and `Read` models per resource.
- **Runs standalone** — routes are backed by an in-memory dict, so the output works with **no database setup**.
- **Complete package** — `__init__.py`, `schemas.py`, `routes.py`, `main.py` and a generated `README.md` with run instructions and curl examples.
- **`crudgen init`** — writes an editable `crudgen.spec.json` starter spec.
- **Tested with stdlib `unittest`** — the whole suite runs with zero pip installs.

## Installation

```bash
git clone <repo-url>
cd fastapi-crud-scaffold
pip install -e .
```

That installs the `crudgen` command. No runtime dependencies are pulled in.
Prefer not to install? Run it straight from the repository root:

```bash
python -m crudgen --help
```

## Quick start

### Mode 1 — inline fields

```bash
crudgen generate --name Product --fields "name:str,price:float,in_stock:bool" --out ./generated
```

### Mode 2 — JSON spec

```bash
crudgen init                                        # writes crudgen.spec.json
crudgen generate --spec examples/product.json --out ./generated
```

`examples/product.json`:

```json
{
  "name": "Product",
  "prefix": "/products",
  "fields": [
    { "name": "name", "type": "str" },
    { "name": "price", "type": "float" },
    { "name": "in_stock", "type": "bool", "required": false },
    { "name": "released_at", "type": "datetime", "required": false }
  ]
}
```

### What you get

```text
generated/
├── __init__.py     # makes the folder importable as a package
├── schemas.py      # Pydantic v2 Create / Update / Read models
├── routes.py       # APIRouter: list, get, create, update, delete
├── main.py         # FastAPI app that mounts the router
└── README.md       # how to run and exercise the generated API
```

A slice of the generated `routes.py`:

```python
@router.post("/products", response_model=ProductRead, status_code=201, summary="Create a product")
def create_product(payload: ProductCreate) -> ProductRead:
    """Create a new ``Product`` and store it in memory."""
    global _next_id
    _next_id += 1
    product = ProductRead(id=_next_id, **payload.model_dump())
    _store[_next_id] = product
    return product
```

And the matching `schemas.py`:

```python
class ProductCreate(BaseModel):
    """Payload used to create a new ``Product``."""

    name: str
    price: float
    in_stock: Optional[bool] = None
    released_at: Optional[datetime] = None
```

Run the generated app (needs `fastapi` + `uvicorn` in *your* environment):

```bash
pip install fastapi uvicorn
uvicorn generated.main:app --reload
```

## Field syntax

`--fields` takes comma-separated `name:type` pairs.

| Type | Pydantic annotation | Notes |
|------|---------------------|-------|
| `str` | `str` | alias: `string` |
| `int` | `int` | alias: `integer` |
| `float` | `float` | alias: `double` |
| `bool` | `bool` | alias: `boolean` |
| `datetime` | `datetime` | ISO 8601 strings; `from datetime import datetime` is added to the schemas when used |

**Required vs optional.** Every field is required by default. Pass
`--required name,price` to keep only those fields required — everything else
becomes `Optional[T] = None` in the `Create` schema. Inside a JSON spec you can
instead flag individual fields with `"required": false`, or list them in a
top-level `"required"` array.

Requiredness precedence (highest first):

1. `--required` CLI flag
2. per-field `"required"` key in the spec
3. top-level `"required"` array in the spec
4. default — required

## CLI reference

| Command / flag | Description | Default |
|---|---|---|
| `crudgen generate` | Generate a CRUD slice | — |
| `--name <Model>` | Model name, inline mode (exclusive with `--spec`) | — |
| `--fields <list>` | Inline fields, comma-separated `name:type` pairs | — |
| `--spec <file>` | JSON spec file (exclusive with `--name`) | — |
| `--out <dir>` | Output directory | `./generated` |
| `--required <a,b>` | Fields kept required; the rest become optional | all required |
| `--prefix <path>` | URL prefix for the generated routes | `/<model>s` (e.g. `/products`) |
| `--force` | Overwrite existing generated files | off |
| `crudgen init` | Write a starter `crudgen.spec.json` | — |
| `init --out <dir>` | Where to write the starter spec | `.` |
| `init --force` | Overwrite an existing spec file | off |
| `--version` | Print the version and exit | — |

Exit codes: `0` on success, `2` on a user error (bad fields, missing spec,
refused overwrite). argparse handles usage errors itself.

### Spec file format

```json
{
  "name": "Product",
  "prefix": "/products",
  "required": ["name"],
  "fields": [
    "name:str",
    { "name": "price", "type": "float" },
    { "name": "in_stock", "type": "bool", "required": false }
  ]
}
```

Accepted top-level keys: `name`, `prefix`, `required`, `fields`. Field entries
are either `"name:type"` strings or objects with `name`, `type` and an optional
boolean `required`. The field name `id` is reserved (the API assigns it).

## Running the tests

The suite uses only stdlib `unittest` — no pip installs required:

```bash
python -m unittest discover -s tests -v
```

It also runs under pytest (which is what CI uses):

```bash
pip install pytest
pytest
```

It covers field parsing, spec loading, generated-file syntax validity
(`py_compile` on every generated file) and end-to-end CLI runs into temp
directories.

### Continuous integration

Every push runs the full suite on **Ubuntu and Windows** across **Python 3.9–3.12**, then installs the package and executes `crudgen --help` to prove the console entry point works:

```yaml
# .github/workflows/ci.yml
- run: pip install pytest
- run: python -m pytest
- run: pip install . && crudgen --help
```

## License

MIT — see [LICENSE](LICENSE).
Copyright © 2026 Youssef Elgharib.
