"""Tests for spec-file loading and model construction."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from crudgen.errors import CrudgenError
from crudgen.spec import (
    SPEC_FILENAME,
    load_spec,
    model_from_spec,
    starter_spec,
)


class LoadSpecTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def _write(self, text, name="spec.json"):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_loads_valid_json_file(self):
        path = self._write('{"name": "Product", "fields": ["name:str"]}')
        data = load_spec(path)
        self.assertEqual(data["name"], "Product")

    def test_missing_file_rejected(self):
        with self.assertRaises(CrudgenError):
            load_spec(str(self.dir / "nope.json"))

    def test_invalid_json_rejected(self):
        path = self._write("{ not json")
        with self.assertRaises(CrudgenError):
            load_spec(path)

    def test_non_object_root_rejected(self):
        path = self._write('["name:str"]')
        with self.assertRaises(CrudgenError):
            load_spec(path)


class ModelFromSpecTests(unittest.TestCase):
    def test_string_and_dict_fields(self):
        spec = {
            "name": "Product",
            "fields": [
                "name:str",
                {"name": "price", "type": "float"},
            ],
        }
        model = model_from_spec(spec)
        self.assertEqual(model.name, "Product")
        self.assertEqual([f.name for f in model.fields], ["name", "price"])
        self.assertTrue(all(f.required for f in model.fields))
        # prefix derived from the model name when not given
        self.assertEqual(model.prefix, "/products")

    def test_default_prefix_pluralises(self):
        model = model_from_spec({"name": "Category", "fields": ["title:str"]})
        self.assertEqual(model.prefix, "/categories")

    def test_prefix_from_spec(self):
        spec = {"name": "Product", "prefix": "/api/items/", "fields": ["name:str"]}
        self.assertEqual(model_from_spec(spec).prefix, "/api/items")

    def test_prefix_override_wins(self):
        spec = {"name": "Product", "prefix": "/api/items", "fields": ["name:str"]}
        model = model_from_spec(spec, prefix_override="/other")
        self.assertEqual(model.prefix, "/other")

    def test_field_level_required_flag(self):
        spec = {
            "name": "Product",
            "fields": [
                {"name": "name", "type": "str"},
                {"name": "note", "type": "str", "required": False},
            ],
        }
        model = model_from_spec(spec)
        required = {f.name for f in model.fields if f.required}
        self.assertEqual(required, {"name"})

    def test_spec_level_required_list(self):
        spec = {
            "name": "Product",
            "required": ["name"],
            "fields": ["name:str", "note:str"],
        }
        model = model_from_spec(spec)
        required = {f.name for f in model.fields if f.required}
        self.assertEqual(required, {"name"})

    def test_cli_required_beats_field_flag(self):
        spec = {
            "name": "Product",
            "fields": [
                {"name": "name", "type": "str"},
                {"name": "note", "type": "str", "required": False},
            ],
        }
        model = model_from_spec(spec, cli_required=["note"])
        required = {f.name for f in model.fields if f.required}
        self.assertEqual(required, {"note"})

    def test_cli_required_beats_spec_list(self):
        spec = {
            "name": "Product",
            "required": ["name"],
            "fields": ["name:str", "note:str"],
        }
        model = model_from_spec(spec, cli_required=["note"])
        required = {f.name for f in model.fields if f.required}
        self.assertEqual(required, {"note"})

    def test_missing_name_rejected(self):
        with self.assertRaises(CrudgenError):
            model_from_spec({"fields": ["name:str"]})

    def test_empty_fields_rejected(self):
        with self.assertRaises(CrudgenError):
            model_from_spec({"name": "Product", "fields": []})

    def test_unknown_top_level_key_rejected(self):
        spec = {"name": "Product", "fields": ["name:str"], "requird": ["name"]}
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)

    def test_unknown_field_key_rejected(self):
        spec = {
            "name": "Product",
            "fields": [{"name": "name", "type": "str", "required": True, "req": True}],
        }
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)

    def test_unknown_required_name_rejected(self):
        spec = {"name": "Product", "required": ["nope"], "fields": ["name:str"]}
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)

    def test_unknown_field_type_rejected(self):
        spec = {"name": "Product", "fields": [{"name": "name", "type": "decimal"}]}
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)

    def test_non_bool_required_rejected(self):
        spec = {
            "name": "Product",
            "fields": [{"name": "name", "type": "str", "required": "yes"}],
        }
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)

    def test_duplicate_field_rejected(self):
        spec = {"name": "Product", "fields": ["name:str", "name:int"]}
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)

    def test_reserved_id_field_rejected(self):
        spec = {"name": "Product", "fields": [{"name": "id", "type": "int"}]}
        with self.assertRaises(CrudgenError):
            model_from_spec(spec)


class StarterSpecTests(unittest.TestCase):
    def test_starter_spec_is_valid_json(self):
        data = json.loads(starter_spec())
        self.assertEqual(set(data), {"name", "prefix", "fields"})

    def test_starter_spec_builds_a_model(self):
        model = model_from_spec(json.loads(starter_spec()))
        self.assertEqual(model.name, "Product")
        self.assertEqual(model.prefix, "/products")
        self.assertEqual(len(model.fields), 4)
        types = {f.name: f.type for f in model.fields}
        self.assertEqual(types["released_at"], "datetime")

    def test_starter_spec_filename_constant(self):
        self.assertEqual(SPEC_FILENAME, "crudgen.spec.json")


if __name__ == "__main__":
    unittest.main()
