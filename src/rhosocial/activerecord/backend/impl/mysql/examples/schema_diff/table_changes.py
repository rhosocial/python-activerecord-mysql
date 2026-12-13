"""
Schema diff: detect table-level changes (add, remove, modify).

Supported versions: MySQL 5.6+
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
    backend.introspect_and_adapt()
    dialect = backend.dialect

    # Clean up any leftover tables
    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        DropTableStatement,
    )
    expr = DropTableStatement(dialect, Table(dialect, "users"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    expr = DropTableStatement(dialect, Table(dialect, "orders"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    from rhosocial.activerecord.backend.schema import (  # noqa: E402
        SyncSchemaSnapshotBuilder,
    )
    from rhosocial.activerecord.backend.impl.mysql.schema.differ import (  # noqa: E402
        MySQLSchemaDiffer,
    )
    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        CreateTableStatement, ColumnDefinition,
     ColumnConstraint,
        ColumnNotNullConstraint, ColumnPrimaryKeyConstraint,
    )
    from rhosocial.activerecord.backend.expression.types import (  # noqa: E402
        IntegerType, VarCharType, DecimalType,
    )
    from rhosocial.activerecord.backend.expression.objects import Table

    builder = SyncSchemaSnapshotBuilder(backend.introspector, dialect)
    snapshot_before = builder.build()

    # Create one table, drop another (if it existed)
    expr = CreateTableStatement(
        dialect=dialect, table=Table(dialect, "users"), columns=[
            ColumnDefinition(dialect, "id"[0], TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                ], attributes=TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[1]),
            ColumnDefinition(dialect, "name", VarCharType(dialect, 100)),
        ]
    )
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    expr = CreateTableStatement(
        dialect=dialect, table=Table(dialect, "orders"), columns=[
            ColumnDefinition(dialect, "id"[0], TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                ], attributes=TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[1]),
            ColumnDefinition(dialect, "user_id", IntegerType(dialect)),
            ColumnDefinition(dialect, "amount", DecimalType(dialect, 10, 2)),
        ]
    )
    sql, params = expr.to_sql()
    backend.execute(sql, params)

    snapshot_after = builder.build()

    differ = MySQLSchemaDiffer()
    diff = differ.compare(snapshot_before, snapshot_after)

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    print(f"Added tables:   {diff.added_tables}")
    print(f"Removed tables: {diff.removed_tables}")
    print(f"Modified tables:{diff.modified_tables}")
    print(f"Diff is empty:  {diff.is_empty}")

    # ============================================================
    # SECTION: Teardown (necessary for execution, reference only)
    # ============================================================
    expr = DropTableStatement(dialect, Table(dialect, "users"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    expr = DropTableStatement(dialect, Table(dialect, "orders"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    backend.disconnect()
