"""
MySQL JSON_TABLE - Convert JSON data to relational format (MySQL 8.0+).

Demonstrates using MySQLJSONTableExpression with QueryStatement to build
a SELECT query that flattens JSON array data into relational rows.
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
        username=os.getenv("MYSQL_USERNAME", "root"),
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

    drop_table = DropTableStatement(dialect=dialect, table=Table(dialect, "orders"), if_exists=True)
    sql, params = drop_table.to_sql()
    backend.execute(sql, params)

    create_table = CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, "orders"),
        columns=[
            ColumnDefinition(
                "id",
                TableMigrationManager.integer_auto_increment_parts(None, "INT")[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, "INT")[1]),
            ColumnDefinition("order_data", "JSON"),
        ],
        if_not_exists=True,
    )
    sql, params = create_table.to_sql()
    backend.execute(sql, params)

    insert = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "orders"),
        columns=["order_data"],
        source=ValuesSource(
            dialect,
            [
                [
                    Parameter(
                        dialect,
                        '{"customer": "Alice", "items": '
                        '[{"product": "Widget", "qty": 5, "price": 10.00}, '
                        '{"product": "Gadget", "qty": 3, "price": 15.00}]}',
                    )
                ],
                [Parameter(dialect, '{"customer": "Bob", "items": [{"product": "Widget", "qty": 2, "price": 10.00}]}')],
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
    from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (  # noqa: E402
        MySQLJSONTableExpression,
        JSONTableColumn,
    )
    from rhosocial.activerecord.backend.expression.objects import Table
    from rhosocial.activerecord.backend.expression.sources import NamedRelationRef

    json_table = MySQLJSONTableExpression(
        dialect=dialect,
        json_doc="o.order_data",
        path="$.items[*]",
        columns=[
            JSONTableColumn(name="product", type="VARCHAR(100)", path="$.product"),
            JSONTableColumn(name="qty", type="INT", path="$.qty"),
            JSONTableColumn(name="price", type="DECIMAL(10,2)", path="$.price"),
        ],
        alias="items",
    )

    json_table_sql, json_table_params = json_table.to_sql()
    print(f"JSON_TABLE SQL: {json_table_sql}")

    # Build the query using QueryStatement with a comma-separated FROM clause
    # (equivalent to an implicit CROSS JOIN).
    # Note: MySQLJSONTableExpression is not yet in the FromSourceType validation whitelist,
    # so we temporarily disable strict validation when generating SQL.
    query = QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "id", table="o"),
            Column(dialect, "product", table="items"),
            Column(dialect, "qty", table="items"),
            Column(dialect, "price", table="items"),
        ],
        from_=[
            NamedRelationRef(dialect, Table(dialect, "orders"), alias="o"),
            json_table,
        ],
    )

    # Temporarily disable strict validation to allow MySQLJSONTableExpression in FROM
    original_strict = dialect.strict_validation
    dialect.strict_validation = False
    sql, params = query.to_sql()
    dialect.strict_validation = original_strict
    print(f"Query SQL: {sql}")

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    result = backend.execute(sql, params)
    print(f"Rows returned: {len(result.data) if result.data else 0}")
    for row in result.data or []:
        print(f" {row}")

    # ============================================================
    # SECTION: Teardown (necessary for execution, reference only)
    # ============================================================
    backend.disconnect()
