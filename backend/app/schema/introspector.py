import pymysql

from app.models.domain import (
    ColumnModel,
    ForeignKeyModel,
    SchemaModel,
    TableModel,
)
from app.schema.parser import build_dependency_order, detect_relationships


def introspect_mysql(
    host: str,
    port: int,
    database: str,
    username: str,
    password: str,
) -> SchemaModel:
    """Introspect MySQL database via INFORMATION_SCHEMA."""
    conn = pymysql.connect(
        host=host,
        port=port,
        user=username,
        password=password,
        database=database,
        cursorclass=pymysql.cursors.DictCursor,
    )

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, COLUMN_TYPE,
                       IS_NULLABLE, COLUMN_KEY, EXTRA, COLUMN_DEFAULT
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = %s
                ORDER BY TABLE_NAME, ORDINAL_POSITION
                """,
                (database,),
            )
            columns_raw = cursor.fetchall()

            cursor.execute(
                """
                SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = %s AND REFERENCED_TABLE_NAME IS NOT NULL
                """,
                (database,),
            )
            fks_raw = cursor.fetchall()

        tables_map: dict[str, TableModel] = {}

        for row in columns_raw:
            table_name = row["TABLE_NAME"]
            if table_name not in tables_map:
                tables_map[table_name] = TableModel(name=table_name)

            col_key = row["COLUMN_KEY"] or ""
            tables_map[table_name].columns.append(
                ColumnModel(
                    name=row["COLUMN_NAME"],
                    data_type=row["COLUMN_TYPE"],
                    nullable=row["IS_NULLABLE"] == "YES",
                    primary_key=col_key == "PRI",
                    auto_increment="auto_increment" in (row["EXTRA"] or "").lower(),
                    unique=col_key == "UNI",
                    default=str(row["COLUMN_DEFAULT"]) if row["COLUMN_DEFAULT"] is not None else None,
                )
            )

        for row in fks_raw:
            table_name = row["TABLE_NAME"]
            if table_name in tables_map:
                tables_map[table_name].foreign_keys.append(
                    ForeignKeyModel(
                        column=row["COLUMN_NAME"],
                        referenced_table=row["REFERENCED_TABLE_NAME"],
                        referenced_column=row["REFERENCED_COLUMN_NAME"],
                    )
                )

        schema = SchemaModel(tables=list(tables_map.values()))
        schema.relationships = detect_relationships(schema)
        schema.dependency_order = build_dependency_order(schema)
        return schema

    finally:
        conn.close()
