"""
JOIN queries - INNER JOIN and LEFT JOIN.
"""
from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================
import os
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType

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

    drop_customers = DropTableStatement(dialect=dialect, table=Table(dialect, "customers"), if_exists=True)
    sql, params = drop_customers.to_sql()
    backend.execute(sql, params)

    drop_orders = DropTableStatement(dialect=dialect, table=Table(dialect, "orders"), if_exists=True)
    sql, params = drop_orders.to_sql()
    backend.execute(sql, params)

    create_customers = CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, "customers"),
        columns=[
            ColumnDefinition(
                "id",
                TableMigrationManager.integer_auto_increment_parts(None, "INT")[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, "INT")[1]),
            ColumnDefinition(
                "name",
                "VARCHAR(100)",
                constraints=[ColumnConstraint(None, branch=ColumnNotNullConstraint(None))],
            ),
            ColumnDefinition("email", "VARCHAR(100)"),
        ],
        if_not_exists=True,
    )
    sql, params = create_customers.to_sql()
    backend.execute(sql, params)

    create_orders = CreateTableStatement(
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
            ColumnDefinition("customer_id", "INT"),
            ColumnDefinition("total", "DECIMAL(10,2)"),
            ColumnDefinition("status", "VARCHAR(20)"),
        ],
        if_not_exists=True,
    )
    sql, params = create_orders.to_sql()
    backend.execute(sql, params)

    insert_customers = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "customers"),
        columns=["name", "email"],
        source=ValuesSource(
            dialect,
            [
                [Parameter(dialect, "Alice"), Parameter(dialect, "alice@example.com")],
                [Parameter(dialect, "Bob"), Parameter(dialect, "bob@example.com")],
            ],
        ),
    )
    sql, params = insert_customers.to_sql()
    backend.execute(sql, params)

    insert_orders = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "orders"),
        columns=["customer_id", "total", "status"],
        source=ValuesSource(
            dialect,
            [
                [Parameter(dialect, 1), Parameter(dialect, 100.00), Parameter(dialect, "completed")],
                [Parameter(dialect, 1), Parameter(dialect, 50.00), Parameter(dialect, "pending")],
                [Parameter(dialect, 2), Parameter(dialect, 75.00), Parameter(dialect, "completed")],
            ],
        ),
    )
    sql, params = insert_orders.to_sql()
    backend.execute(sql, params)

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        QueryStatement,
        Column,
        WhereClause,
    )
    from rhosocial.activerecord.backend.expression.predicates import ComparisonPredicate  # noqa: E402
    from rhosocial.activerecord.backend.expression.objects import Table
    from rhosocial.activerecord.backend.expression.sources import NamedRelationRef

    # An alias belongs to the row source, not to the catalogue entry: the table is
    # `customers`, and `c` is what this one query calls it.
    customers = NamedRelationRef(dialect, Table(dialect, "customers"), alias="c")
    orders = NamedRelationRef(dialect, Table(dialect, "orders"), alias="o")

    query = QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "name", table="c"),
            Column(dialect, "total", table="o"),
            Column(dialect, "status", table="o"),
        ],
        from_=[
            customers,
            orders,
        ],
        where=WhereClause(
            dialect,
            condition=ComparisonPredicate(
                dialect,
                "AND",
                ComparisonPredicate(
                    dialect,
                    "=",
                    Column(dialect, "id", table="c"),
                    Column(dialect, "customer_id", table="o"),
                ),
                ComparisonPredicate(
                    dialect,
                    "=",
                    Column(dialect, "status", table="o"),
                    Parameter(dialect, "completed"),
                ),
            ),
        ),
    )

    sql, params = query.to_sql()
    print(f"SQL: {sql}")
    print(f"Params: {params}")

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    options = ExecutionOptions(stmt_type=StatementType.DQL)
    result = backend.execute(sql, params, options=options)
    print(f"Rows returned: {len(result.data) if result.data else 0}")
    for row in result.data or []:
        print(f" {row}")

    # ============================================================
    # SECTION: Teardown (necessary for execution, reference only)
    # ============================================================
    backend.disconnect()
