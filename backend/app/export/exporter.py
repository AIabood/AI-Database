import csv
import io
import json
import re
from typing import Any

import pymysql

from app.models.domain import ColumnModel, ForeignKeyModel, Project


def export_sql(project: Project) -> str:
    lines: list[str] = ["-- SeedForge Generated SQL", ""]
    for table_name, rows in project.generated_data.items():
        if not rows:
            continue
        columns = list(rows[0].keys())
        col_list = ", ".join(f"`{c}`" for c in columns)
        lines.append(f"-- Table: {table_name}")
        for row in rows:
            values = ", ".join(_sql_value(row[c]) for c in columns)
            lines.append(f"INSERT INTO `{table_name}` ({col_list}) VALUES ({values});")
        lines.append("")
    return "\n".join(lines)


def export_csv(project: Project) -> dict[str, str]:
    result: dict[str, str] = {}
    for table_name, rows in project.generated_data.items():
        if not rows:
            continue
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        result[table_name] = output.getvalue()
    return result


def export_json(project: Project) -> str:
    return json.dumps(project.generated_data, indent=2, default=str)


def execute_insert(
    project: Project,
    host: str,
    port: int,
    database: str,
    username: str,
    password: str,
) -> int:
    conn = pymysql.connect(
        host=host,
        port=port,
        user=username,
        password=password,
        database=database,
    )
    total = 0
    try:
        with conn.cursor() as cursor:
            table_order = list(project.db_schema.dependency_order if project.db_schema else project.generated_data)
            if project.db_schema:
                table_order = _order_tables_for_insert(project.db_schema, table_order)

            inserted_ids: dict[str, list[Any]] = {}
            for table_name in table_order:
                rows = project.generated_data.get(table_name, [])
                if not rows:
                    continue
                table_schema = None
                if project.db_schema:
                    table_schema = next((t for t in project.db_schema.tables if t.name == table_name), None)

                columns = list(rows[0].keys())
                columns = [c for c in columns if not _is_auto_increment_primary_key(table_schema, c)]
                if not columns:
                    continue

                col_list = ", ".join(f"`{c}`" for c in columns)
                placeholders = ", ".join(["%s"] * len(columns))
                sql = f"INSERT INTO `{table_name}` ({col_list}) VALUES ({placeholders})"
                pk_column = _find_primary_key(table_schema)
                for row_index, row in enumerate(rows):
                    values = []
                    for c in columns:
                        value = row[c]
                        column_schema = _find_column(table_schema, c)
                        fk = _find_foreign_key(table_schema, c)
                        if fk and value is not None:
                            value = _resolve_foreign_key_value(value, fk, inserted_ids, row_index)
                        value = _sanitize_value(value, column_schema, used_values={})
                        values.append(value)
                    try:
                        cursor.execute(sql, values)
                    except pymysql.err.IntegrityError as exc:
                        if "Duplicate entry" in str(exc) and pk_column:
                            continue
                        raise
                    total += 1
                    if table_schema and pk_column and cursor.lastrowid:
                        inserted_ids.setdefault(table_name, []).append(cursor.lastrowid)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return total


def _find_column(table_schema: Any, column_name: str) -> ColumnModel | None:
    if not table_schema:
        return None
    return next((c for c in table_schema.columns if c.name == column_name), None)


def _sanitize_value(value: Any, column_schema: ColumnModel | None, used_values: set[Any] | None = None) -> Any:
    if value is None:
        return None

    if column_schema is None:
        return value

    data_type = (column_schema.data_type or "").lower()

    if "bool" in data_type:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "on"}:
                return True
            if normalized in {"false", "0", "no", "off"}:
                return False
        return bool(value)

    if "json" in data_type:
        if isinstance(value, str):
            try:
                json.loads(value)
                return value
            except json.JSONDecodeError:
                return json.dumps({"value": value})
        if isinstance(value, (dict, list)):
            return json.dumps(value)

    if isinstance(value, str):
        if "int" in data_type:
            try:
                value = int(value)
            except (TypeError, ValueError):
                value = 0
            value = max(min(value, 2147483647), -2147483648)
            return value
        if column_schema.max_length:
            value = value[: column_schema.max_length]
        elif "varchar" in (column_schema.data_type or "").lower() or "char" in (column_schema.data_type or "").lower():
            value = value[:255]
        if column_schema.enum_values and value not in column_schema.enum_values:
            value = column_schema.enum_values[0]
        if column_schema.unique and used_values is not None and value in used_values:
            suffix = 2
            base = value
            while f"{base}-{suffix}" in used_values:
                suffix += 1
            value = f"{base}-{suffix}"
    elif isinstance(value, (int, float)):
        if column_schema.data_type and "int" in column_schema.data_type.lower() and not isinstance(value, bool):
            value = max(min(int(value), 2147483647), -2147483648)
        if column_schema.data_type and "decimal" in column_schema.data_type.lower():
            match = re.search(r"decimal\((\d+),(\d+)\)", column_schema.data_type.lower())
            if match:
                precision, scale = map(int, match.groups())
                factor = 10 ** scale
                value = round(max(min(float(value), 10 ** (precision - scale) - 1 / factor), -(10 ** (precision - scale))), scale)
        if column_schema.data_type and "tinyint" in column_schema.data_type.lower():
            value = max(min(int(value), 127), -128)
    return value


def _find_foreign_key(table_schema: Any, column_name: str) -> ForeignKeyModel | None:
    if not table_schema:
        return None
    return next((fk for fk in table_schema.foreign_keys if fk.column == column_name), None)


def _resolve_foreign_key_value(value: Any, fk: ForeignKeyModel, inserted_ids: dict[str, list[Any]], row_index: int) -> Any:
    parent_ids = inserted_ids.get(fk.referenced_table, [])
    if parent_ids:
        if value in parent_ids:
            return value
        return parent_ids[row_index % len(parent_ids)]
    return value


def _find_primary_key(table_schema: Any) -> ColumnModel | None:
    if not table_schema:
        return None
    return next((c for c in table_schema.columns if c.primary_key), None)


def _is_auto_increment_primary_key(table_schema: Any, column_name: str) -> bool:
    if not table_schema:
        return False
    column = next((c for c in table_schema.columns if c.name == column_name), None)
    return bool(column and column.primary_key and column.auto_increment)


def _order_tables_for_insert(schema: Any, table_order: list[str]) -> list[str]:
    ordered = list(table_order)
    if not schema or not schema.tables:
        return ordered

    table_names = [name for name in ordered if name in {table.name for table in schema.tables}]
    remaining = [name for name in {table.name for table in schema.tables} if name not in table_names]
    table_names.extend(remaining)

    indegree = {name: 0 for name in table_names}
    dependents: dict[str, list[str]] = {name: [] for name in table_names}

    for table_name in table_names:
        table = next((table for table in schema.tables if table.name == table_name), None)
        if not table:
            continue
        for fk in table.foreign_keys:
            if fk.referenced_table in indegree and fk.referenced_table != table_name:
                indegree[table_name] += 1
                dependents[fk.referenced_table].append(table_name)

    queue = [name for name, degree in indegree.items() if degree == 0]
    resolved: list[str] = []
    while queue:
        current = queue.pop(0)
        resolved.append(current)
        for child in dependents.get(current, []):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)

    if len(resolved) < len(table_names):
        resolved.extend([name for name in table_names if name not in resolved])
    return resolved


def _sql_value(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    escaped = str(value).replace("'", "''")
    return f"'{escaped}'"
