import re
from collections import defaultdict, deque

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from app.models.domain import (
    ColumnModel,
    ForeignKeyModel,
    RelationshipModel,
    RelationshipType,
    SchemaAnalysisReport,
    SchemaModel,
    TableModel,
)


def parse_sql_schema(sql_content: str, dialect: str = "mysql") -> SchemaModel:
    """Parse MySQL or PostgreSQL DDL from SQL file content into SchemaModel."""
    if dialect not in {"mysql", "postgres"}:
        raise ValueError(f"Unsupported SQL dialect: {dialect}")

    tables: dict[str, TableModel] = {}
    pending_indexes: list[tuple[str, list[str]]] = []

    try:
        statements = sqlglot.parse(sql_content, dialect=dialect)
    except Exception as exc:
        raise ValueError(f"Failed to parse SQL: {exc}") from exc

    for statement in statements:
        if isinstance(statement, exp.Create) and statement.args.get("kind") == "INDEX":
            index_expr = statement.this
            params = index_expr.args.get("params") if isinstance(index_expr, exp.Index) else None
            index_table = index_expr.args.get("table") if isinstance(index_expr, exp.Index) else None
            if index_table and params:
                index_columns = [
                    ordered.this.name
                    for ordered in params.args.get("columns", [])
                    if isinstance(ordered.this, exp.Column)
                ]
                if len(index_columns) > 1:
                    raise ValueError("Composite indexes are not supported by the project schema model")
                pending_indexes.append((_normalize_name(index_table.name), index_columns))
            continue

        if isinstance(statement, exp.Create):
            table_expr = statement.find(exp.Schema)
            table_node = statement.find(exp.Table)
            if not table_expr or not table_node:
                continue

            table_name = _normalize_name(table_node.name)
            columns: list[ColumnModel] = []
            foreign_keys: list[ForeignKeyModel] = []

            for col_def in table_expr.find_all(exp.ColumnDef):
                col_name = _normalize_name(col_def.name)
                col_type = col_def.find(exp.DataType)
                type_str = col_type.sql(dialect=dialect) if col_type else "VARCHAR(255)"

                constraints = [
                    constraint.kind
                    for constraint in col_def.find_all(exp.ColumnConstraint)
                ]
                default_expr = col_def.find(exp.DefaultColumnConstraint)
                default_val = default_expr.this.sql(dialect=dialect) if default_expr else None

                enum_vals = None
                if col_type and col_type.this == exp.DataType.Type.ENUM:
                    enum_vals = [e.name for e in col_def.find_all(exp.Literal)]

                max_len = _extract_max_length(type_str)

                columns.append(
                    ColumnModel(
                        name=col_name,
                        data_type=type_str,
                        nullable=not any(
                            isinstance(
                                constraint,
                                (exp.NotNullColumnConstraint, exp.PrimaryKeyColumnConstraint),
                            )
                            for constraint in constraints
                        ),
                        primary_key=any(
                            isinstance(constraint, exp.PrimaryKeyColumnConstraint)
                            for constraint in constraints
                        ),
                        auto_increment=any(
                            isinstance(
                                constraint,
                                (
                                    exp.AutoIncrementColumnConstraint,
                                    exp.GeneratedAsIdentityColumnConstraint,
                                ),
                            )
                            for constraint in constraints
                        ),
                        unique=any(
                            isinstance(constraint, exp.UniqueColumnConstraint)
                            for constraint in constraints
                        ),
                        default=default_val,
                        max_length=max_len,
                        enum_values=enum_vals,
                    )
                )

            for constraint in table_expr.expressions:
                if isinstance(constraint, exp.PrimaryKey):
                    primary_columns = [
                        _normalize_name(column.name)
                        for column in constraint.expressions
                        if isinstance(column, (exp.Column, exp.Identifier))
                    ]
                    for column_name in primary_columns:
                        column = next((item for item in columns if item.name == column_name), None)
                        if column is None:
                            raise ValueError(
                                f"Primary key in '{table_name}' references unknown column '{column_name}'"
                            )
                        column.primary_key = True
                        column.nullable = False
                elif isinstance(constraint, exp.UniqueColumnConstraint):
                    unique_schema = constraint.this
                    unique_columns = [
                        _normalize_name(column.name)
                        for column in getattr(unique_schema, "expressions", [])
                        if isinstance(column, (exp.Column, exp.Identifier))
                    ]
                    if len(unique_columns) > 1:
                        raise ValueError(
                            "Composite unique constraints are not supported by the project schema model"
                        )
                    for column_name in unique_columns:
                        column = next((item for item in columns if item.name == column_name), None)
                        if column is None:
                            raise ValueError(
                                f"Unique constraint in '{table_name}' references unknown column '{column_name}'"
                            )
                        column.unique = True

            for fk in table_expr.find_all(exp.ForeignKey):
                reference = fk.args.get("reference")
                reference_schema = reference.this if reference else None
                ref_table = (
                    reference_schema.this
                    if isinstance(reference_schema, exp.Schema)
                    else reference_schema
                )
                local_columns = [
                    _normalize_name(column.name)
                    for column in fk.expressions
                    if isinstance(column, (exp.Column, exp.Identifier))
                ]
                reference_columns = [
                    _normalize_name(column.name)
                    for column in getattr(reference_schema, "expressions", [])
                    if isinstance(column, (exp.Column, exp.Identifier))
                ]
                if isinstance(ref_table, exp.Table) and local_columns and reference_columns:
                    if len(local_columns) != len(reference_columns):
                        raise ValueError(
                            f"Foreign key in '{table_name}' has mismatched column counts"
                        )
                    if len(local_columns) > 1:
                        raise ValueError(
                            "Composite foreign keys are not supported by the project schema model"
                        )
                    foreign_keys.extend(
                        ForeignKeyModel(
                            column=local_column,
                            referenced_table=_normalize_name(ref_table.name),
                            referenced_column=reference_column,
                        )
                        for local_column, reference_column in zip(
                            local_columns, reference_columns
                        )
                    )

            tables[table_name] = TableModel(
                name=table_name,
                columns=columns,
                foreign_keys=foreign_keys,
            )

    for table_name, index_columns in pending_indexes:
        table = tables.get(table_name)
        if table is None:
            raise ValueError(f"Index references unknown table '{table_name}'")
        for column_name in index_columns:
            if not any(column.name == column_name for column in table.columns):
                raise ValueError(
                    f"Index on '{table_name}' references unknown column '{column_name}'"
                )
            if column_name not in table.indexes:
                table.indexes.append(column_name)

    schema = SchemaModel(tables=list(tables.values()))
    if not schema.tables:
        raise ValueError("No CREATE TABLE statements found in SQL")
    schema.relationships = detect_relationships(schema)
    schema.dependency_order = build_dependency_order(schema)
    return schema


def analyze_schema(schema: SchemaModel, dialect: str = "mysql") -> SchemaAnalysisReport:
    errors: list[str] = []
    warnings: list[str] = []

    if not schema.tables:
        errors.append("No tables found in schema")

    column_count = sum(len(t.columns) for t in schema.tables)
    fk_count = sum(len(t.foreign_keys) for t in schema.tables)

    table_names = {table.name for table in schema.tables}
    columns_by_table = {
        table.name: {column.name for column in table.columns}
        for table in schema.tables
    }
    if len(table_names) != len(schema.tables):
        errors.append("Schema contains duplicate table names")
    for table in schema.tables:
        column_names = columns_by_table[table.name]
        if len(column_names) != len(table.columns):
            errors.append(f"Table '{table.name}' contains duplicate column names")
        if not table.columns:
            errors.append(f"Table '{table.name}' has no columns")
        for column in table.columns:
            if not _is_valid_data_type(column.data_type, dialect):
                errors.append(
                    f"Column '{table.name}.{column.name}' has an invalid data type for {dialect}"
                )
        if not any(c.primary_key for c in table.columns):
            warnings.append(f"Table '{table.name}' has no primary key")
        for index_column in table.indexes:
            if index_column not in column_names:
                errors.append(
                    f"Index in '{table.name}' references unknown column '{index_column}'"
                )
        for fk in table.foreign_keys:
            if fk.column not in column_names:
                errors.append(
                    f"FK in '{table.name}' references unknown local column '{fk.column}'"
                )
            if fk.referenced_table not in table_names:
                errors.append(
                    f"FK in '{table.name}.{fk.column}' references unknown table '{fk.referenced_table}'"
                )
            elif fk.referenced_column not in columns_by_table[fk.referenced_table]:
                errors.append(
                    f"FK in '{table.name}.{fk.column}' references unknown column "
                    f"'{fk.referenced_table}.{fk.referenced_column}'"
                )

    orphan_tables = _find_orphan_tables(schema)
    for t in orphan_tables:
        warnings.append(f"Table '{t}' has no relationships to other tables")

    return SchemaAnalysisReport(
        table_count=len(schema.tables),
        column_count=column_count,
        foreign_key_count=fk_count,
        errors=errors,
        warnings=warnings,
    )


def _is_valid_data_type(data_type: str, dialect: str) -> bool:
    normalized = data_type.strip()
    simple_type = re.fullmatch(
        r"[A-Za-z][A-Za-z0-9_]*(?:\s+[A-Za-z][A-Za-z0-9_]*)?"
        r"(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?"
        r"(?:\s+(?:UNSIGNED|ZEROFILL|WITH TIME ZONE|WITHOUT TIME ZONE))?"
        r"(?:\[\])*",
        normalized,
        flags=re.IGNORECASE,
    )
    enum_type = re.fullmatch(
        r"ENUM\s*\(\s*'(?:''|[^'])*'(?:\s*,\s*'(?:''|[^'])*')*\s*\)",
        normalized,
        flags=re.IGNORECASE,
    )
    if dialect == "mysql" and enum_type:
        return True
    if not simple_type:
        return False
    try:
        statements = sqlglot.parse(
            f"SELECT CAST(NULL AS {normalized})",
            dialect=dialect,
        )
    except (ParseError, ValueError):
        return False
    cast = statements[0].find(exp.Cast) if len(statements) == 1 else None
    return (
        len(statements) == 1
        and isinstance(statements[0], exp.Select)
        and cast is not None
        and isinstance(cast.args.get("to"), exp.DataType)
    )


def detect_relationships(schema: SchemaModel) -> list[RelationshipModel]:
    relationships: list[RelationshipModel] = []
    fk_targets: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)

    for table in schema.tables:
        for fk in table.foreign_keys:
            rel_type = (
                RelationshipType.SELF_REFERENCE
                if fk.referenced_table == table.name
                else RelationshipType.ONE_TO_MANY
            )
            relationships.append(
                RelationshipModel(
                    type=rel_type,
                    from_table=fk.referenced_table,
                    from_column=fk.referenced_column,
                    to_table=table.name,
                    to_column=fk.column,
                )
            )
            fk_targets[(fk.referenced_table, fk.referenced_column)].append(
                (table.name, fk.column)
            )

    return relationships


def build_dependency_order(schema: SchemaModel) -> list[str]:
    """Topological sort of tables based on foreign key dependencies."""
    graph: dict[str, set[str]] = defaultdict(set)
    in_degree: dict[str, int] = {t.name: 0 for t in schema.tables}

    for table in schema.tables:
        for fk in table.foreign_keys:
            if fk.referenced_table != table.name:
                graph[fk.referenced_table].add(table.name)
                in_degree[table.name] = in_degree.get(table.name, 0) + 1

    queue = deque([name for name, deg in in_degree.items() if deg == 0])
    order: list[str] = []

    while queue:
        node = queue.popleft()
        order.append(node)
        for neighbor in graph.get(node, []):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    if len(order) != len(schema.tables):
        remaining = [t.name for t in schema.tables if t.name not in order]
        order.extend(remaining)

    return order


def _find_orphan_tables(schema: SchemaModel) -> list[str]:
    connected: set[str] = set()
    for rel in schema.relationships:
        connected.add(rel.from_table)
        connected.add(rel.to_table)
    return [t.name for t in schema.tables if t.name not in connected and len(schema.tables) > 1]


def _normalize_name(name: str) -> str:
    return name.strip("`").strip('"')


def _extract_max_length(type_str: str) -> int | None:
    match = re.search(r"\((\d+)\)", type_str)
    return int(match.group(1)) if match else None
