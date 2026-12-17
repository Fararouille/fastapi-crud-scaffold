"""Tests for naming helpers."""

from __future__ import annotations

import unittest

from crudgen.naming import default_prefix, normalize_prefix, pluralize, snake_case


class NamingTests(unittest.TestCase):
    def test_snake_case(self):
        self.assertEqual(snake_case("Product"), "product")
        self.assertEqual(snake_case("OrderItem"), "order_item")
        self.assertEqual(snake_case("product"), "product")

    def test_pluralize(self):
        self.assertEqual(pluralize("product"), "products")
        self.assertEqual(pluralize("category"), "categories")
        self.assertEqual(pluralize("box"), "boxes")
        self.assertEqual(pluralize("dish"), "dishes")

    def test_default_prefix(self):
        self.assertEqual(default_prefix("Product"), "/products")
        self.assertEqual(default_prefix("Category"), "/categories")

    def test_normalize_prefix(self):
        self.assertEqual(normalize_prefix("products"), "/products")
        self.assertEqual(normalize_prefix("/products/"), "/products")
        self.assertEqual(normalize_prefix("/products"), "/products")


if __name__ == "__main__":
    unittest.main()
