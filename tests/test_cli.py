"""End-to-end CLI tests (in-process and via ``python -m crudgen``)."""

from __future__ import annotations

import contextlib
import io
import json
import py_compile
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from crudgen import __version__
from crudgen.cli import main

REPO_ROOT = Path(__file__).resolve().parents[1]
SPEC_PATH = REPO_ROOT / "examples" / "product.json"


def compile_python_files(directory):
    """Run py_compile over every .py file in a directory."""
    for path in sorted(Path(directory).glob("*.py")):
        py_compile.compile(str(path), doraise=True)


class GenerateCommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _run(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_inline_mode_generates_compilable_code(self):
        out = self.dir / "generated"
        code, stdout, _ = self._run(
            [
                "generate",
                "--name", "Product",
                "--fields", "name:str,price:float,in_stock:bool",
                "--out", str(out),
            ]
        )
        self.assertEqual(code, 0)
        self.assertIn("Generated Product CRUD slice", stdout)
        for name in ("__init__.py", "schemas.py", "routes.py", "main.py", "README.md"):
            self.assertTrue((out / name).is_file(), name)
        compile_python_files(out)

    def test_inline_mode_respects_required_flag(self):
        out = self.dir / "generated"
        code, _, _ = self._run(
            [
                "generate",
                "--name", "Product",
                "--fields", "name:str,price:float",
                "--required", "name",
                "--out", str(out),
            ]
        )
        self.assertEqual(code, 0)
        content = (out / "schemas.py").read_text(encoding="utf-8")
        self.assertIn("    name: str", content)
        self.assertIn("    price: Optional[float] = None", content)
        compile_python_files(out)

    def test_spec_mode_generates_compilable_code(self):
        out = self.dir / "from_spec"
        code, _, _ = self._run(
            ["generate", "--spec", str(SPEC_PATH), "--out", str(out)]
        )
        self.assertEqual(code, 0)
        schemas = (out / "schemas.py").read_text(encoding="utf-8")
        self.assertIn("from datetime import datetime", schemas)
        self.assertIn("    released_at: Optional[datetime] = None", schemas)
        routes = (out / "routes.py").read_text(encoding="utf-8")
        self.assertIn('@router.get("/products"', routes)
        compile_python_files(out)

    def test_name_without_fields_fails(self):
        code, _, stderr = self._run(
            ["generate", "--name", "Product", "--out", str(self.dir / "g")]
        )
        self.assertEqual(code, 2)
        self.assertIn("--fields", stderr)

    def test_fields_with_spec_fails(self):
        code, _, stderr = self._run(
            [
                "generate",
                "--spec", str(SPEC_PATH),
                "--fields", "name:str",
                "--out", str(self.dir / "g"),
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("cannot be combined", stderr)

    def test_unknown_required_field_fails(self):
        code, _, stderr = self._run(
            [
                "generate",
                "--name", "Product",
                "--fields", "name:str",
                "--required", "nope",
                "--out", str(self.dir / "g"),
            ]
        )
        self.assertEqual(code, 2)
        self.assertIn("nope", stderr)

    def test_name_and_spec_are_mutually_exclusive(self):
        with self.assertRaises(SystemExit):
            self._run(
                [
                    "generate",
                    "--name", "Product",
                    "--spec", str(SPEC_PATH),
                    "--out", str(self.dir / "g"),
                ]
            )

    def test_missing_spec_file_fails(self):
        code, _, stderr = self._run(
            ["generate", "--spec", str(self.dir / "absent.json"), "--out", str(self.dir / "g")]
        )
        self.assertEqual(code, 2)
        self.assertIn("not found", stderr)

    def test_overwrite_requires_force(self):
        out = self.dir / "generated"
        args = [
            "generate",
            "--name", "Product",
            "--fields", "name:str",
            "--out", str(out),
        ]
        self.assertEqual(self._run(args)[0], 0)
        code, _, stderr = self._run(args)
        self.assertEqual(code, 2)
        self.assertIn("--force", stderr)
        self.assertEqual(self._run(args + ["--force"])[0], 0)


class InitCommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _run(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_init_writes_a_usable_spec(self):
        code, stdout, _ = self._run(["init", "--out", str(self.dir)])
        self.assertEqual(code, 0)
        spec_path = self.dir / "crudgen.spec.json"
        self.assertTrue(spec_path.is_file())
        self.assertIn("crudgen.spec.json", stdout)
        data = json.loads(spec_path.read_text(encoding="utf-8"))
        self.assertEqual(data["name"], "Product")

        # the written spec can be fed straight back into generate
        out = self.dir / "generated"
        code, _, _ = self._run(["generate", "--spec", str(spec_path), "--out", str(out)])
        self.assertEqual(code, 0)
        compile_python_files(out)

    def test_init_refuses_to_overwrite(self):
        self.assertEqual(self._run(["init", "--out", str(self.dir)])[0], 0)
        code, _, stderr = self._run(["init", "--out", str(self.dir)])
        self.assertEqual(code, 2)
        self.assertIn("--force", stderr)
        self.assertEqual(self._run(["init", "--out", str(self.dir), "--force"])[0], 0)


class ModuleInvocationTests(unittest.TestCase):
    """Run the CLI the way a user does: ``python -m crudgen ...``."""

    def _run_module(self, args):
        return subprocess.run(
            [sys.executable, "-m", "crudgen", *args],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_version_flag(self):
        proc = self._run_module(["--version"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(__version__, proc.stdout)

    def test_end_to_end_generate(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "generated"
        proc = self._run_module(
            [
                "generate",
                "--name", "Product",
                "--fields", "name:str,price:float,in_stock:bool",
                "--out", str(out),
            ]
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue((out / "routes.py").is_file())
        compile_python_files(out)

    def test_pyproject_declares_console_script(self):
        pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('crudgen = "crudgen.cli:main"', pyproject)
        # the entry-point target must be importable
        from crudgen.cli import main as entry_point

        self.assertTrue(callable(entry_point))


if __name__ == "__main__":
    unittest.main()
