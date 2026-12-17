"""Command-line interface for crudgen."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .errors import CrudgenError
from .fields import Model, parse_fields, validate_identifier
from .generator import generate
from .naming import default_prefix, normalize_prefix
from .spec import SPEC_FILENAME, load_spec, model_from_spec, starter_spec


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse command tree."""
    parser = argparse.ArgumentParser(
        prog="crudgen",
        description=(
            "Generate a FastAPI CRUD slice (Pydantic v2 schemas, APIRouter "
            "routes, app entrypoint, README) from a field list or a JSON spec."
        ),
    )
    parser.add_argument(
        "--version", action="version", version=f"crudgen {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate_parser = subparsers.add_parser(
        "generate", help="generate a FastAPI CRUD slice"
    )
    mode = generate_parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--name",
        metavar="MODEL",
        help="model name for inline mode, e.g. Product (exclusive with --spec)",
    )
    mode.add_argument(
        "--spec",
        metavar="FILE",
        help="path to a JSON spec file (exclusive with --name)",
    )
    generate_parser.add_argument(
        "--fields",
        metavar="LIST",
        help="inline fields, comma separated name:type pairs "
        '(e.g. "name:str,price:float,in_stock:bool")',
    )
    generate_parser.add_argument(
        "--out",
        metavar="DIR",
        default="./generated",
        help="output directory (default: ./generated)",
    )
    generate_parser.add_argument(
        "--required",
        metavar="LIST",
        help="comma-separated field names that stay required; every other "
        "field becomes optional in the create schema",
    )
    generate_parser.add_argument(
        "--prefix",
        metavar="PATH",
        help="URL prefix for the generated routes "
        "(default: pluralised model name, e.g. /products)",
    )
    generate_parser.add_argument(
        "--force", action="store_true", help="overwrite existing generated files"
    )

    init_parser = subparsers.add_parser(
        "init", help=f"write a starter {SPEC_FILENAME} spec file"
    )
    init_parser.add_argument(
        "--out",
        metavar="DIR",
        default=".",
        help=f"directory for the starter spec (default: .)",
    )
    init_parser.add_argument(
        "--force", action="store_true", help="overwrite an existing spec file"
    )
    return parser


def _split_required(raw: Optional[str]) -> Optional[List[str]]:
    """Split a ``--required`` value into a list (None stays None)."""
    if raw is None:
        return None
    return raw.split(",")


def _cmd_generate(args: argparse.Namespace) -> int:
    """Implementation of ``crudgen generate``."""
    required = _split_required(args.required)

    if args.spec:
        if args.fields:
            raise CrudgenError("--fields cannot be combined with --spec")
        data = load_spec(args.spec)
        model = model_from_spec(
            data, cli_required=required, prefix_override=args.prefix
        )
    else:
        if not args.fields:
            raise CrudgenError(
                'inline mode requires --fields (e.g. --fields "name:str,price:float")'
            )
        name = validate_identifier(args.name, "model name")
        fields = parse_fields(args.fields, required=required)
        if args.prefix:
            prefix = normalize_prefix(args.prefix)
        else:
            prefix = default_prefix(name)
        model = Model(name=name, prefix=prefix, fields=tuple(fields))

    written = generate(model, args.out, force=args.force)

    out_path = Path(args.out).resolve()
    print(f"Generated {model.name} CRUD slice in {out_path}")
    for path in written:
        print(f"  - {path.name}")

    package = out_path.name
    if package.isidentifier():
        print(f"Next step: from the parent directory run: uvicorn {package}.main:app --reload")
    else:
        print(
            f"warning: output directory name {package!r} is not a valid Python "
            "identifier; rename the directory before running uvicorn",
            file=sys.stderr,
        )
    return 0


def _cmd_init(args: argparse.Namespace) -> int:
    """Implementation of ``crudgen init``."""
    target = Path(args.out) / SPEC_FILENAME
    if target.exists() and not args.force:
        raise CrudgenError(f"{target} already exists (use --force to overwrite)")
    if target.exists() and not target.is_file():
        raise CrudgenError(f"{target} exists and is not a file")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(starter_spec())
    print(f"Wrote {target}")
    print(
        f"Edit it, then run: crudgen generate --spec {target} --out ./generated"
    )
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point for the ``crudgen`` console script."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            return _cmd_generate(args)
        if args.command == "init":
            return _cmd_init(args)
    except CrudgenError as exc:
        print(f"crudgen: error: {exc}", file=sys.stderr)
        return 2
    return 0
