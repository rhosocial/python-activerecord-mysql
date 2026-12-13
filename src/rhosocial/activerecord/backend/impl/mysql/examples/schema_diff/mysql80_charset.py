"""
Schema diff: MySQL 5.6 vs 8.0 — charset and collation differences.

MySQL 8.0 changed the default charset from latin1 to utf8mb4 and the
default collation from latin1_swedish_ci to utf8mb4_0900_ai_ci. This
manifests in introspected column metadata (charset, collation fields).

When comparing snapshots from different major versions, these metadata
differences may appear in the diff output.

Supported versions: MySQL 5.6/5.7 — defaults to latin1/charset per column.
                     MySQL 8.0+ — defaults to utf8mb4 per column.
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
        IntegerType, VarCharType,
    )

    expr = DropTableStatement(dialect, Table(dialect, "demo"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    # Create table without explicit charset to inherit database/server default
    expr = CreateTableStatement(
        dialect=dialect, table=Table(dialect, "demo"), columns=[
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

    # ============================================================
    # SECTION: Business Logic (the pattern to learn)
    # ============================================================
    from rhosocial.activerecord.backend.schema import (  # noqa: E402
        SyncSchemaSnapshotBuilder,
    )
    from rhosocial.activerecord.backend.expression.objects import Table

    builder = SyncSchemaSnapshotBuilder(backend.introspector, dialect)
    snapshot = builder.build()

    # Inspect column-level charset/collation metadata (version-dependent)
    if "demo" in snapshot.tables:
        for col in snapshot.tables["demo"].columns:
            print(f"Column '{col.name}':")
            print(f"  data_type:   {col.data_type}")
            print(f"  charset:     {col.charset}")
            print(f"  collation:   {col.collation}")
            print(f"  char_max_len: {col.character_maximum_length}")

    # ============================================================
    # SECTION: Teardown (necessary for execution, reference only)
    # ============================================================
    expr = DropTableStatement(dialect, Table(dialect, "demo"), if_exists=True)
    sql, params = expr.to_sql()
    backend.execute(sql, params)
    backend.disconnect()
