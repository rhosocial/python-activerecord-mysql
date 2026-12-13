"""
Window functions using user variables - MySQL 5.7 and earlier fallback.

Note: This example provides window function alternatives for MySQL 5.6/5.7
which do not support built-in window functions introduced in MySQL 8.0.

Supported versions: MySQL 5.6, 5.7
Unsupported versions: MySQL 8.0+

For MySQL 8.0+, see: query/window.py

This example uses user variables to emulate:
- ROW_NUMBER() OVER (PARTITION BY region ORDER BY amount DESC)
- SUM(amount) OVER (PARTITION BY region)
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
    from rhosocial.activerecord.backend.expression.objects import Table

    drop_table = DropTableStatement(dialect=dialect, table=Table(dialect, "sales_data"), if_exists=True)
    sql, params = drop_table.to_sql()
    backend.execute(sql, params)

    create_table = CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, "sales_data"),
        columns=[
            ColumnDefinition(
                "id",
                TableMigrationManager.integer_auto_increment_parts(None, "INT")[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, "INT")[1]),
            ColumnDefinition("salesperson", "VARCHAR(100)"),
            ColumnDefinition("region", "VARCHAR(50)"),
            ColumnDefinition("amount", "DECIMAL(10,2)"),
        ],
        if_not_exists=True,
    )
    sql, params = create_table.to_sql()
    backend.execute(sql, params)

    insert = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "sales_data"),
        columns=["salesperson", "region", "amount"],
        source=ValuesSource(
            dialect,
            [
                [Parameter(dialect, "Alice"), Parameter(dialect, "North"), Parameter(dialect, 1000)],
                [Parameter(dialect, "Alice"), Parameter(dialect, "North"), Parameter(dialect, 1500)],
                [Parameter(dialect, "Bob"), Parameter(dialect, "North"), Parameter(dialect, 1200)],
                [Parameter(dialect, "Bob"), Parameter(dialect, "South"), Parameter(dialect, 1800)],
                [Parameter(dialect, "Charlie"), Parameter(dialect, "South"), Parameter(dialect, 2000)],
            ],
        ),
    )
    sql, params = insert.to_sql()
    backend.execute(sql, params)

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    # Using user variables to emulate window functions in MySQL 5.6/5.7
    # Row number with partition by region and order by amount DESC
    sql = """
    SELECT
        salesperson,
        region,
        amount,
        @row_num := IF(@current_region = region,
            @row_num + 1,
            1) AS row_num,
        @current_region := region
    FROM sales_data,
        (SELECT @row_num := 0, @current_region := '') AS vars
    ORDER BY region, amount DESC
    """
    params = ()

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    result = backend.execute(sql, params)
    print(f"Rows returned: {len(result.data) if result.data else 0}")
    for row in result.data or []:
        print(f" {row}")

    backend.disconnect()
