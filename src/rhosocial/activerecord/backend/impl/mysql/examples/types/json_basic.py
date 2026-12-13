"""
MySQL JSON functions - JSON_EXTRACT, JSON_UNQUOTE.

Supported versions: MySQL 5.7+
Unsupported versions: MySQL 5.6 (use json_mysql56.py instead)
"""
from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================
import os
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig

if __name__ == "__main__":
    config = MySQLConnectionConfig(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "test"),
        username=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        charset="utf8mb4",
    )
    backend = MySQLBackend(connection_config=config)
    backend.connect()
    dialect = backend.dialect

    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        CreateTableStatement,
        InsertStatement,
        ValuesSource,
        DropTableStatement,
    )
    from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter  # noqa: E402
    from rhosocial.activerecord.backend.expression.statements import (  # noqa: E402
        ColumnConstraint,
        ColumnDefinition,
        ColumnNotNullConstraint,
        ColumnPrimaryKeyConstraint,
    )

    drop_table = DropTableStatement(dialect=dialect, table=Table(dialect, "documents"), if_exists=True)
    sql, params = drop_table.to_sql()
    backend.execute(sql, params)

    # Create table with JSON column (MySQL 5.7+)
    create_table = CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, "documents"),
        columns=[
            ColumnDefinition(
                "id",
                TableMigrationManager.integer_auto_increment_parts(None, "INT")[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, "INT")[1]),
            ColumnDefinition("data", "JSON"),
        ],
        if_not_exists=True,
    )
    sql, params = create_table.to_sql()
    backend.execute(sql, params)

    insert = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "documents"),
        columns=["data"],
        source=ValuesSource(
            dialect,
            [
                [Parameter(dialect, '{"name": "Alice", "age": 30, "tags": ["a", "b"]}')],
                [Parameter(dialect, '{"name": "Bob", "age": 25, "tags": ["c"]}')],
            ],
        ),
    )
    sql, params = insert.to_sql()
    backend.execute(sql, params)

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        QueryStatement,
        Column,
    )
    from rhosocial.activerecord.backend.impl.mysql.functions.json import json_extract, json_unquote  # noqa: E402
    from rhosocial.activerecord.backend.expression.objects import Table

    query = QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "id"),
            json_unquote(dialect, json_extract(dialect, Column(dialect, "data"), "$.name")).as_("name"),
            json_extract(dialect, Column(dialect, "data"), "$.age").as_("age"),
        ],
        from_=Table(dialect, "documents"),
    )

    sql, params = query.to_sql()
    print(f"SQL: {sql}")
    print(f"Params: {params}")

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    result = backend.execute(sql, params)
    print(f"Rows returned: {len(result.data) if result.data else 0}")
    for row in result.data or []:
        print(f" {row}")

    backend.disconnect()
