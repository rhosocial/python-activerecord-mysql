"""
Quick Start: Connect to MySQL and execute queries.

This example demonstrates:
1. How to establish a connection to MySQL
2. How to view connection information
3. How to execute expression-based queries
4. How to access query results and handle transactions
"""
from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402

# ============================================================
# SECTION: Connection Setup
# ============================================================
import os

from rhosocial.activerecord.backend.expression import (
    CreateTableStatement,
    DropTableStatement,
    InsertStatement,
    QueryStatement,
    ValuesSource,
    WhereClause,
)
from rhosocial.activerecord.backend.expression.column_types.column import Column
from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
from rhosocial.activerecord.backend.expression.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.expression.objects import Table

# Create connection configuration
if __name__ == "__main__":
    config = MySQLConnectionConfig(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database=os.getenv("MYSQL_DATABASE", "test_db"),
        username=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "password"),
    )

    # Create backend instance and connect
    backend = MySQLBackend(connection_config=config)
    backend.connect()
    dialect = backend.dialect

    dql_options = ExecutionOptions(stmt_type=StatementType.DQL)
    ddl_options = ExecutionOptions(stmt_type=StatementType.DDL)


    def execute_expression(expression, options=None):
        sql, params = expression.to_sql()
        print(f"SQL: {sql}")
        print(f"Params: {params}")
        return backend.execute(sql, params, options=options)


    def create_demo_tables():
        users_table = CreateTableStatement(
            dialect=dialect,
            table=Table(dialect, "quickstart_users"),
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
                ColumnDefinition("status", "VARCHAR(20)"),
            ],
            if_not_exists=True,
        )
        execute_expression(users_table, ddl_options)

        logs_table = CreateTableStatement(
            dialect=dialect,
            table=Table(dialect, "quickstart_logs"),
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
                    "message",
                    "VARCHAR(255)",
                    constraints=[ColumnConstraint(None, branch=ColumnNotNullConstraint(None))],
                ),
            ],
            if_not_exists=True,
        )
        execute_expression(logs_table, ddl_options)


    def seed_demo_data():
        insert_users = InsertStatement(
            dialect=dialect,
            into=Table(dialect, "quickstart_users"),
            columns=["name", "status"],
            source=ValuesSource(
                dialect,
                [
                    [Parameter(dialect, "Alice"), Parameter(dialect, "active")],
                    [Parameter(dialect, "Bob"), Parameter(dialect, "inactive")],
                ],
            ),
        )
        execute_expression(insert_users)


    create_demo_tables()
    seed_demo_data()

    # ============================================================
    # SECTION: View Connection Information
    # ============================================================
    print(f"Connected to: {config.host}:{config.port}")
    print(f"Database: {config.database}")
    print(f"User: {config.username}")

    # ============================================================
    # SECTION: Execute Queries
    # ============================================================
    query = QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "id"),
            Column(dialect, "name"),
            Column(dialect, "status"),
        ],
        from_=Table(dialect, "quickstart_users"),
        where=WhereClause(
            dialect,
            condition=ComparisonPredicate(
                dialect,
                "=",
                Column(dialect, "status"),
                Parameter(dialect, "active"),
            ),
        ),
    )
    result = execute_expression(query, dql_options)

    # ============================================================
    # SECTION: Access Query Results
    # ============================================================
    print(f"Result data: {result.data}")
    print(f"Rows: {result.affected_rows}")
    print(f"Duration: {result.duration:.3f}s")
    print(f"Last insert ID: {result.last_insert_id}")

    if result.data:
        row = result.data[0]
        print(f"Value from first row: {row['name']}")

    # ============================================================
    # SECTION: Execute Parameterized Queries (Recommended)
    # ============================================================
    filtered_query = QueryStatement(
        dialect=dialect,
        select=[
            Column(dialect, "id"),
            Column(dialect, "name"),
            Column(dialect, "status"),
        ],
        from_=Table(dialect, "quickstart_users"),
        where=WhereClause(
            dialect,
            condition=ComparisonPredicate(
                dialect,
                "=",
                Column(dialect, "id"),
                Parameter(dialect, 1),
            )
            & ComparisonPredicate(
                dialect,
                "=",
                Column(dialect, "status"),
                Parameter(dialect, "active"),
            ),
        ),
    )
    result = execute_expression(filtered_query, dql_options)
    print(f"Parameterized query result: {result.data}")

    # ============================================================
    # SECTION: Handle Transactions
    # ============================================================
    with backend.transaction():
        insert_log = InsertStatement(
            dialect=dialect,
            into=Table(dialect, "quickstart_logs"),
            columns=["message"],
            source=ValuesSource(dialect, [[Parameter(dialect, "quickstart transaction")]]),
        )
        execute_expression(insert_log)

    logs_query = QueryStatement(
        dialect=dialect,
        select=[Column(dialect, "id"), Column(dialect, "message")],
        from_=Table(dialect, "quickstart_logs"),
    )
    result = execute_expression(logs_query, dql_options)
    print(f"Transaction result: {result.data}")

    # ============================================================
    # SECTION: Error Handling
    # ============================================================
    try:
        invalid_query = QueryStatement(
            dialect=dialect,
            select=[Column(dialect, "id")],
            from_=Table(dialect, "nonexistent_table"),
        )
        execute_expression(invalid_query, dql_options)
    except Exception as error:
        print(f"Error: {error}")

    # ============================================================
    # SECTION: Disconnect
    # ============================================================
    drop_logs = DropTableStatement(dialect=dialect, table=Table(dialect, "quickstart_logs"), if_exists=True)
    execute_expression(drop_logs, ddl_options)

    drop_users = DropTableStatement(dialect=dialect, table=Table(dialect, "quickstart_users"), if_exists=True)
    execute_expression(drop_users, ddl_options)

    backend.disconnect()

    # ============================================================
    # SECTION: Summary
    # ============================================================
    # Key points:
    # 1. Create MySQLConnectionConfig with connection parameters
    # 2. Create MySQLBackend with the config and call backend.connect()
    # 3. Use expressions to create schema, insert data, and query data
    # 4. Use backend.transaction() for transaction control
    # 5. Access QueryResult.data for returned rows
    # 6. Disconnect and clean up when done
