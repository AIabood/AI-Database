import json
import unittest

from app.export.exporter import _order_tables_for_insert, _sanitize_value
from app.models.domain import ColumnModel, ForeignKeyModel, SchemaModel, TableModel


class ExporterSanitizationTests(unittest.TestCase):
    def test_truncates_string_values_to_max_length(self) -> None:
        column = ColumnModel(name="phone", data_type="varchar(10)", max_length=10)
        self.assertEqual(_sanitize_value("12345678901", column), "1234567890")

    def test_clamps_decimal_values_to_schema_precision(self) -> None:
        column = ColumnModel(name="rating", data_type="decimal(2,1)")
        self.assertEqual(_sanitize_value(15.6, column), 9.9)

    def test_avoids_duplicate_unique_values(self) -> None:
        column = ColumnModel(name="sku", data_type="varchar(20)", unique=True)
        self.assertEqual(_sanitize_value("ABC", column, used_values={"ABC"}), "ABC-2")

    def test_converts_string_values_for_integer_columns(self) -> None:
        column = ColumnModel(name="order_id", data_type="int")
        self.assertEqual(_sanitize_value("2147483648", column), 2147483647)

    def test_orders_tables_to_insert_parents_before_children(self) -> None:
        schema = SchemaModel(
            tables=[
                TableModel(name="orders", columns=[ColumnModel(name="id", data_type="int", primary_key=True)]),
                TableModel(
                    name="payments",
                    columns=[ColumnModel(name="id", data_type="int", primary_key=True)],
                    foreign_keys=[ForeignKeyModel(column="order_id", referenced_table="orders", referenced_column="id")],
                ),
            ]
        )
        ordered = _order_tables_for_insert(schema, ["payments", "orders"])
        self.assertEqual(ordered, ["orders", "payments"])

    def test_wraps_plain_strings_for_json_columns(self) -> None:
        column = ColumnModel(name="details", data_type="json")
        value = _sanitize_value("Invalid value.", column)
        self.assertEqual(json.loads(value), {"value": "Invalid value."})

    def test_converts_boolean_strings_for_boolean_columns(self) -> None:
        column = ColumnModel(name="active", data_type="boolean")
        self.assertTrue(_sanitize_value("yes", column))


if __name__ == "__main__":
    unittest.main()
