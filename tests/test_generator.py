"""Tests for the generator: files, content and syntax validity."""

from __future__ import annotations

import py_compile
import tempfile
import unittest
from pathlib import Path

from crudgen.errors import CrudgenError
from crudgen.fields import Field, Model
from crudgen.generator import generate, render_schemas
from crudgen.naming import default_prefix


def sample_model(with_datetime=False):
    fields = [
        Field("name", "str"),
        Field("price", "float"),
        Field("in_stock", "bool", required=False),
    ]
    if with_datetime:
        fields.append(Field("released_at", "datetime", required=False))
    return Model(name="Product", prefix=default_prefix("Product"), fields=tuple(fields))


class GenerateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _out(self):
        return self.dir / "generated"

    def test_creates_expected_files(self):
        written = generate(sample_model(), str(self._out()))
        names = sorted(path.name for path in written)
        self.assertEqual(
            names,
            ["README.md", "__init__.py", "main.py", "routes.py", "schemas.py"],
        )
        for name in names:
            self.assertTrue((self._out() / name).is_file(), name)

    def test_generated_python_is_syntactically_valid(self):
        written = generate(sample_model(with_datetime=True), str(self._out()))
        for path in written:
            if path.suffix == ".py":
                py_compile.compile(str(path), doraise=True)

    def test_schemas_content(self):
        generate(sample_model(), str(self._out()))
        content = (self._out() / "schemas.py").read_text(encoding="utf-8")
        self.assertIn("class ProductCreate(BaseModel):", content)
        self.assertIn("class ProductUpdate(BaseModel):", content)
        self.assertIn("class ProductRead(BaseModel):", content)
        self.assertIn("    id: int", content)
        self.assertIn("    name: str", content)
        self.assertIn("    in_stock: Optional[bool] = None", content)
        # update schema forces every field optional
        self.assertIn("    price: Optional[float] = None", content)
        # no datetime field -> no datetime import
        self.assertNotIn("from datetime import datetime", content)

    def test_schemas_imports_datetime_when_used(self):
        generate(sample_model(with_datetime=True), str(self._out()))
        content = (self._out() / "schemas.py").read_text(encoding="utf-8")
        self.assertIn("from datetime import datetime", content)
        self.assertIn("    released_at: Optional[datetime] = None", content)

    def test_render_schemas_without_fields_does_not_crash(self):
        model = Model(name="Empty", prefix="/empties", fields=())
        content = render_schemas(model)
        self.assertIn("class EmptyCreate(BaseModel):", content)
        self.assertIn("class EmptyRead(BaseModel):", content)

    def test_routes_content(self):
        generate(sample_model(), str(self._out()))
        content = (self._out() / "routes.py").read_text(encoding="utf-8")
        self.assertIn('@router.get("/products"', content)
        self.assertIn('@router.get("/products/{product_id}"', content)
        self.assertIn('@router.post("/products"', content)
        self.assertIn('@router.put("/products/{product_id}"', content)
        self.assertIn('@router.delete("/products/{product_id}"', content)
        self.assertIn("def create_product(payload: ProductCreate)", content)
        self.assertIn("status_code=204", content)
        self.assertIn("_store", content)

    def test_main_content(self):
        generate(sample_model(), str(self._out()))
        content = (self._out() / "main.py").read_text(encoding="utf-8")
        self.assertIn("from .routes import router", content)
        self.assertIn('app = FastAPI(title="Product API"', content)
        self.assertIn("app.include_router(router)", content)

    def test_readme_content(self):
        generate(sample_model(), str(self._out()))
        content = (self._out() / "README.md").read_text(encoding="utf-8")
        self.assertIn("# Product API", content)
        self.assertIn("`/products`", content)
        self.assertIn("uvicorn generated.main:app --reload", content)

    def test_refuses_to_overwrite_without_force(self):
        generate(sample_model(), str(self._out()))
        with self.assertRaises(CrudgenError):
            generate(sample_model(), str(self._out()))

    def test_force_overwrites(self):
        generate(sample_model(), str(self._out()))
        written = generate(sample_model(with_datetime=True), str(self._out()), force=True)
        self.assertEqual(len(written), 5)
        content = (self._out() / "schemas.py").read_text(encoding="utf-8")
        self.assertIn("from datetime import datetime", content)

    def test_output_path_that_is_a_file_rejected(self):
        blocker = self.dir / "blocker"
        blocker.write_text("not a directory", encoding="utf-8")
        with self.assertRaises(CrudgenError):
            generate(sample_model(), str(blocker))

    def test_creates_missing_parent_directories(self):
        nested = self.dir / "a" / "b" / "generated"
        generate(sample_model(), str(nested))
        self.assertTrue((nested / "routes.py").is_file())


if __name__ == "__main__":
    unittest.main()
