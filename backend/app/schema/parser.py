import re
from collections import defaultdict, deque

import sqlglot
from sqlglot import exp

from app.models.domain import (
    ColumnModel,
    ForeignKeyModel,
    RelationshipModel,
    RelationshipType,
    SchemaAnalysisReport,
    SchemaModel,
    TableModel,
)


def parse_sql_schema(sql_content: str) -> SchemaModel:
    """Parse MySQL DDL from SQL file content into internal SchemaModel."""
    tables: dict[str, TableModel] = {}

    try:
        statements = sqlglot.parse(sql_content, dialect="mysql")
    except Exception as exc:
        raise ValueError(f"Failed to parse SQL: {exc}") from exc

    for statement in statements:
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
                type_str = col_type.sql(dialect="mysql") if col_type else "VARCHAR(255)"

                constraints = list(col_def.find_all(exp.ColumnConstraint))
                kind_names = {
                    c.kind.upper() if isinstance(c.kind, str) else str(c.kind).upper()
                    for c in constraints
                }

                default_expr = col_def.find(exp.Default)
                default_val = default_expr.this.sql(dialect="mysql") if default_expr else None

                enum_vals = None
                if col_type and col_type.this == exp.DataType.Type.ENUM:
                    enum_vals = [e.name for e in col_def.find_all(exp.Literal)]

                max_len = _extract_max_length(type_str)

                columns.append(
                    ColumnModel(
                        name=col_name,
                        data_type=type_str,
                        nullable="NOT NULL" not in kind_names,
                        primary_key="PRIMARY KEY" in kind_names,
                        auto_increment="AUTO_INCREMENT" in kind_names,
                        unique="UNIQUE" in kind_names,
                        default=default_val,
                        max_length=max_len,
                        enum_values=enum_vals,
                    )
                )

            for fk in table_expr.find_all(exp.ForeignKey):
                ref_table = fk.find(exp.Table)
                ref_cols = [c.name for c in fk.find(exp.Reference).find_all(exp.Column)]
                local_cols = [c.name for c in fk.find_all(exp.Column) if c.parent == fk]
                if ref_table and local_cols and ref_cols:
                    foreign_keys.append(
                        ForeignKeyModel(
                            column=_normalize_name(local_cols[0]),
                            referenced_table=_normalize_name(ref_table.name),
                            referenced_column=_normalize_name(ref_cols[0]),
                        )
                    )

            tables[table_name] = TableModel(
                name=table_name,
                columns=columns,
                foreign_keys=foreign_keys,
            )

    schema = SchemaModel(tables=list(tables.values()))
    schema.relationships = detect_relationships(schema)
    schema.dependency_order = build_dependency_order(schema)
    return schema


def analyze_schema(schema: SchemaModel) -> SchemaAnalysisReport:
    errors: list[str] = []
    warnings: list[str] = []

    if not schema.tables:
        errors.append("No tables found in schema")

    column_count = sum(len(t.columns) for t in schema.tables)
    fk_count = sum(len(t.foreign_keys) for t in schema.tables)

    table_names = {t.name for t in schema.tables}
    for table in schema.tables:
        if not any(c.primary_key for c in table.columns):
            warnings.append(f"Table '{table.name}' has no primary key")
        for fk in table.foreign_keys:
            if fk.referenced_table not in table_names:
                errors.append(
                    f"FK in '{table.name}.{fk.column}' references unknown table '{fk.referenced_table}'"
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
