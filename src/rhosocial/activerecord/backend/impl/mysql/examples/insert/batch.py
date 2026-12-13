"""
Batch insert with multiple rows.
"""
from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402

# ============================================================
# SECTION: Setup (necessary for execution, reference only)
# ============================================================
import os
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig
from rhosocial.activerecord.backend.expression import (
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression import functions as F
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefaultConstraint,
    ColumnDefinition,
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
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

    # Drop table first for clean setup
    drop_table = DropTableStatement(dialect=dialect, table=Table(dialect, "logs"), if_exists=True)
    sql, params = drop_table.to_sql()
    backend.execute(sql, params)

    create_table = CreateTableStatement(
        dialect=dialect,
        table=Table(dialect, "logs"),
        columns=[
            ColumnDefinition(
                "id",
                TableMigrationManager.integer_auto_increment_parts(None, "INT")[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, "INT")[1]),
            ColumnDefinition("level", "VARCHAR(20)"),
            ColumnDefinition("message", "TEXT"),
            ColumnDefinition(
                "created_at",
                "TIMESTAMP",
                constraints=[
                    ColumnConstraint(
                        None,
                        branch=ColumnDefaultConstraint(None, F.current_timestamp(dialect))
                        ),
                        ],
                        ),
                        ],
                        if_not_exists=True,
                    )
    sql, params = create_table.to_sql()
    backend.execute(sql, params)

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        InsertStatement,
        ValuesSource,
        QueryStatement,
    )
    from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter  # noqa: E402
    from rhosocial.activerecord.backend.expression.value_types.wildcards import AllColumnsWildcard  # noqa: E402
    from rhosocial.activerecord.backend.expression.column_types.column import Column  # noqa: E402
    from rhosocial.activerecord.backend.expression.statements.dql import OrderByClause  # noqa: E402
    from rhosocial.activerecord.backend.expression.objects import Table

    insert_expr = InsertStatement(
        dialect=dialect,
        into=Table(dialect, "logs"),
        source=ValuesSource(
            dialect,
            [
                [Parameter(dialect, "INFO"), Parameter(dialect, "System started")],
                [Parameter(dialect, "DEBUG"), Parameter(dialect, "Loading configuration")],
                [Parameter(dialect, "INFO"), Parameter(dialect, "Application ready")],
                [Parameter(dialect, "WARNING"), Parameter(dialect, "Memory usage high")],
            ],
        ),
        columns=["level", "message"],
    )

    sql, params = insert_expr.to_sql()
    print(f"SQL: {sql}")
    print(f"Params: {params}")

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    result = backend.execute(sql, params)
    print(f"Affected rows: {result.affected_rows}")

    verify_query = QueryStatement(
        dialect=dialect,
        select=[AllColumnsWildcard(dialect)],
        from_=Table(dialect, "logs"),
        order_by=OrderByClause(dialect, [Column(dialect, "id")]),
    )
    options = ExecutionOptions(stmt_type=StatementType.DQL)
    sql, params = verify_query.to_sql()
    result = backend.execute(sql, params, options=options)
    print(f"Total rows in table: {len(result.data) if result.data else 0}")
    for row in result.data or []:
        print(f"  {row}")

    # ============================================================
    # SECTION: Teardown (necessary for execution, reference only)
    # ============================================================
    backend.disconnect()
