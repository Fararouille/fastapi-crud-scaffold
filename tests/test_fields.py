"""Tests for inline field parsing."""

from __future__ import annotations

import unittest

from crudgen.errors import CrudgenError
from crudgen.fields import parse_field, parse_fields, validate_identifier


class ParseFieldsTests(unittest.TestCase):
    def test_parses_simple_inline_fields(self):
        fields = parse_fields("name:str,price:float,in_stock:bool")
        self.assertEqual(
            [(f.name, f.type, f.required) for f in fields],
            [
                ("name", "str", True),
                ("price", "float", True),
                ("in_stock", "bool", True),
            ],
        )

    def test_parses_int_and_datetime(self):
        fields = parse_fields("age:int,created_at:datetime")
        self.assertEqual(fields[0].type, "int")
        self.assertEqual(fields[1].type, "datetime")
        self.assertEqual(fields[1].annotation, "datetime")

    def test_type_aliases(self):
        fields = parse_fields("a:string,b:integer,c:double,d:boolean")
        self.assertEqual([f.type for f in fields], ["str", "int", "float", "bool"])

    def test_whitespace_is_tolerated(self):
        fields = parse_fields(" name : str , price : float ")
        self.assertEqual([f.name for f in fields], ["name", "price"])

    def test_all_fields_required_by_default(self):
        fields = parse_fields("name:str,price:float")
        self.assertTrue(all(f.required for f in fields))

    def test_required_list_marks_other_fields_optional(self):
        fields = parse_fields("name:str,price:float,in_stock:bool", required=["name"])
        required = {f.name for f in fields if f.required}
        self.assertEqual(required, {"name"})

    def test_required_empty_list_makes_all_optional(self):
        fields = parse_fields("name:str", required=[])
        self.assertFalse(fields[0].required)

    def test_missing_type_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("name")

    def test_extra_colon_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_field("name:str:x")

    def test_unknown_type_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("name:decimal")

    def test_empty_field_list_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("")
        with self.assertRaises(CrudgenError):
            parse_fields("   ")

    def test_trailing_comma_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("name:str,")

    def test_duplicate_field_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("name:str,name:int")

    def test_invalid_identifier_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("my-field:str")

    def test_keyword_field_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("class:str")

    def test_reserved_id_field_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("id:int")

    def test_unknown_required_name_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("name:str", required=["missing"])

    def test_empty_required_entry_rejected(self):
        with self.assertRaises(CrudgenError):
            parse_fields("name:str", required=[""])


class ValidateIdentifierTests(unittest.TestCase):
    def test_accepts_plain_name(self):
        self.assertEqual(validate_identifier(" Product ", "model name"), "Product")

    def test_rejects_empty(self):
        with self.assertRaises(CrudgenError):
            validate_identifier("", "model name")

    def test_rejects_keyword(self):
        with self.assertRaises(CrudgenError):
            validate_identifier("lambda", "model name")


if __name__ == "__main__":
    unittest.main()
