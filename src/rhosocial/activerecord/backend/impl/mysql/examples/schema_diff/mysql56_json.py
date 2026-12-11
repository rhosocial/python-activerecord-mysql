"""
Schema diff: MySQL 5.6 vs 8.0 — JSON column type differences.

MySQL 5.6 does not natively support the JSON data type; columns declared as
JSON are stored as LONGTEXT. MySQL 5.7+ introduces a native JSON type with
compact binary storage.

When diff-ing a schema captured from MySQL 5.6 against one from 8.0, or
vice versa, the differ will detect the data type mapping change.

Supported versions: MySQL 5.6 — schema uses LONGTEXT for "JSON" columns.
                     MySQL 5.7+ — schema uses native JSON type.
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

    from rhosocial.activerecord.backend.expression import (  # noqa: E402
        DropTableStatement, CreateTableStatement, ColumnDefinition,
     ColumnConstraint,
        ColumnNotNullConstraint, ColumnPrimaryKeyConstraint,
    )
    from rhosocial.activerecord.backend.expression.types import (  # noqa: E402
        IntegerType, JsonType,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.types.types import (  # noqa: E402
        MySQLLongTextType,
    )

    expr = DropTableStatement(dialect, Table(dialect, "documents56"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    expr = DropTableStatement(dialect, Table(dialect, "documents57"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)

    # Simulate MySQL 5.6: store JSON as TEXT
    expr = CreateTableStatement(
        dialect=dialect, table=Table(dialect, "documents56"), columns=[
            ColumnDefinition(dialect, "id"[0], TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                ], attributes=TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[1]),
            ColumnDefinition(dialect, "data", MySQLLongTextType(dialect)),
        ]
    )
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    # Simulate MySQL 5.7+: native JSON column
    expr = CreateTableStatement(
        dialect=dialect, table=Table(dialect, "documents57"), columns=[
            ColumnDefinition(dialect, "id"[0], TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[0],
                constraints=[
                    ColumnConstraint(None, branch=ColumnNotNullConstraint(None)),
                    ColumnConstraint(None, branch=ColumnPrimaryKeyConstraint(None)),
                ], attributes=TableMigrationManager.integer_auto_increment_parts(None, IntegerType(dialect))[1]),
            ColumnDefinition(dialect, "data", JsonType(dialect)),
        ]
    )
    sql, params = expr.to_sql()
    backend.execute(sql, params)

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    from rhosocial.activerecord.backend.schema import (  # noqa: E402
        SyncSchemaSnapshotBuilder,
    )
    from rhosocial.activerecord.backend.expression.objects import Table

    builder = SyncSchemaSnapshotBuilder(backend.introspector, dialect)
    snapshot = builder.build()

    # ============================================================
    # SECTION: Execution (run the expression)
    # ============================================================
    # Examine the introspected data_type for both tables
    for tbl_name in ("documents56", "documents57"):
        if tbl_name in snapshot.tables:
            for col in snapshot.tables[tbl_name].columns:
                if col.name == "data":
                    print(f"{tbl_name}.data: data_type='{col.data_type}',"
                          f" parsed_type={type(col.parsed_data_type).__name__ if col.parsed_data_type else 'None'}"
                          f" char_max_length={col.character_maximum_length}")

    # ============================================================
    # SECTION: Teardown (necessary for execution, reference only)
    # ============================================================
    expr = DropTableStatement(dialect, Table(dialect, "documents56"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    expr = DropTableStatement(dialect, Table(dialect, "documents57"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    backend.disconnect()
