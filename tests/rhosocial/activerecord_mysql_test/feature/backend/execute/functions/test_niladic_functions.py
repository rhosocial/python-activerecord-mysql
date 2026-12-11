# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/functions/test_niladic_functions.py
"""
MySQL niladic function integration tests.

Verifies that MySQL accepts both the SQL:2003 niladic form (no parentheses)
and the parenthesized form for CURRENT_TIMESTAMP, CURRENT_DATE, CURRENT_TIME
in both DDL DEFAULT and SELECT contexts.

MySQL is unique in accepting both forms:
- CURRENT_TIMESTAMP  (SQL:2003 niladic, standard)
- CURRENT_TIMESTAMP() (MySQL extension with parentheses)

Both are valid in DDL DEFAULT and SELECT contexts across MySQL 5.6+.
"""
from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402

import pytest

from rhosocial.activerecord.backend.expression import (
    CreateTableStatement,
    DropTableStatement,
    QueryStatement,
)
from rhosocial.activerecord.backend.expression.functions.function_call import FunctionCall
from rhosocial.activerecord.backend.expression.functions.datetime import (
    current_timestamp,
    current_date,
    current_time,
    now,
)
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefaultConstraint,
    ColumnDefinition,
    ColumnNotNullConstraint,
    ColumnPrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.expression.types import IntegerType, TimestampType
from rhosocial.activerecord.backend.options import ExecutionOptions
from rhosocial.activerecord.backend.schema import StatementType
from rhosocial.activerecord.backend.expression.objects import Table


DQL_OPTIONS = ExecutionOptions(stmt_type=StatementType.DQL)


class TestNiladicSelectContext:
    """Test niladic functions in SELECT context against real MySQL."""

    def test_select_current_timestamp_niladic(self, mysql_backend):
        """SELECT CURRENT_TIMESTAMP (niladic, no parentheses) works in MySQL."""
        query = QueryStatement(
            dialect=mysql_backend.dialect,
            select=[current_timestamp(mysql_backend.dialect)],
        )
        sql, params = query.to_sql()
        assert sql == "SELECT CURRENT_TIMESTAMP"
        assert "(" not in sql.replace("SELECT ", "")
        result = mysql_backend.execute(sql, params, options=DQL_OPTIONS)
        assert result.data is not None
        assert len(result.data) == 1

    def test_select_current_timestamp_with_parens(self, mysql_backend):
        """SELECT CURRENT_TIMESTAMP() (with parentheses) also works in MySQL."""
        query = QueryStatement(
            dialect=mysql_backend.dialect,
            select=[FunctionCall(mysql_backend.dialect, "CURRENT_TIMESTAMP")],
        )
        sql, params = query.to_sql()
        assert "CURRENT_TIMESTAMP()" in sql
        result = mysql_backend.execute(sql, params, options=DQL_OPTIONS)
        assert result.data is not None
        assert len(result.data) == 1

    def test_select_current_date_niladic(self, mysql_backend):
        """SELECT CURRENT_DATE (niladic) works in MySQL."""
        query = QueryStatement(
            dialect=mysql_backend.dialect,
            select=[current_date(mysql_backend.dialect)],
        )
        sql, params = query.to_sql()
        assert "CURRENT_DATE" in sql
        result = mysql_backend.execute(sql, params, options=DQL_OPTIONS)
        assert result.data is not None
        assert len(result.data) == 1

    def test_select_current_time_niladic(self, mysql_backend):
        """SELECT CURRENT_TIME (niladic) works in MySQL."""
        query = QueryStatement(
            dialect=mysql_backend.dialect,
            select=[current_time(mysql_backend.dialect)],
        )
        sql, params = query.to_sql()
        assert "CURRENT_TIME" in sql
        result = mysql_backend.execute(sql, params, options=DQL_OPTIONS)
        assert result.data is not None
        assert len(result.data) == 1

    def test_select_now(self, mysql_backend):
        """SELECT NOW() (regular function, always with parentheses) works in MySQL."""
        query = QueryStatement(
            dialect=mysql_backend.dialect,
            select=[now(mysql_backend.dialect)],
        )
        sql, params = query.to_sql()
        assert "NOW()" in sql
        result = mysql_backend.execute(sql, params, options=DQL_OPTIONS)
        assert result.data is not None
        assert len(result.data) == 1


class TestNiladicDDLContext:
    """Test niladic functions in DDL DEFAULT context against real MySQL."""

    def test_ddl_default_current_timestamp_niladic(self, mysql_backend):
        """DEFAULT CURRENT_TIMESTAMP (niladic) works in MySQL DDL."""
        dialect = mysql_backend.dialect
        table_name = "test_niladic_ddl_1"

        # Clean up
        mysql_backend.execute(*DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql())

        create = CreateTableStatement(
            dialect=dialect,
            table=Table(dialect, table_name),
            columns=[
                ColumnDefinition(dialect, 
                    "id"[0],
                    TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[0],
                    constraints=[
                        ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect)),
                        ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                    ],
                 attributes=TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[1]),
                ColumnDefinition(
                    dialect,
                    "ts",
                    TimestampType(dialect=dialect),
                    constraints=[
                        ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, current_timestamp(dialect))),
                    ],
                ),
            ],
            if_not_exists=True,
        )
        sql, params = create.to_sql()
        assert "DEFAULT CURRENT_TIMESTAMP" in sql
        assert "DEFAULT CURRENT_TIMESTAMP()" not in sql

        try:
            mysql_backend.execute(sql, params)
            # Verify table was created
            cols = mysql_backend.introspector.list_columns(table_name)
            col_names = [c.name for c in cols]
            assert "ts" in col_names
        finally:
            mysql_backend.execute(*DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql())

    def test_ddl_default_current_timestamp_with_parens(self, mysql_backend):
        """DEFAULT CURRENT_TIMESTAMP() (with parentheses) also works in MySQL DDL."""
        dialect = mysql_backend.dialect
        table_name = "test_niladic_ddl_2"

        # Clean up
        mysql_backend.execute(*DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql())

        create = CreateTableStatement(
            dialect=dialect,
            table=Table(dialect, table_name),
            columns=[
                ColumnDefinition(dialect, 
                    "id"[0],
                    TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[0],
                    constraints=[
                        ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect)),
                        ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                    ],
                 attributes=TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[1]),
                ColumnDefinition(
                    dialect,
                    "ts",
                    TimestampType(dialect=dialect),
                    constraints=[
                        ColumnConstraint(
    dialect,
    branch=ColumnDefaultConstraint(dialect, FunctionCall(dialect, "CURRENT_TIMESTAMP"))
),
                    ],
                ),
            ],
            if_not_exists=True,
        )
        sql, params = create.to_sql()
        assert "DEFAULT CURRENT_TIMESTAMP()" in sql

        try:
            mysql_backend.execute(sql, params)
            # Verify table was created
            cols = mysql_backend.introspector.list_columns(table_name)
            col_names = [c.name for c in cols]
            assert "ts" in col_names
        finally:
            mysql_backend.execute(*DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql())

    def test_ddl_default_current_timestamp_with_precision(self, mysql_backend):
        """DEFAULT CURRENT_TIMESTAMP(6) (with precision) works in MySQL DDL."""
        from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter

        dialect = mysql_backend.dialect
        table_name = "test_niladic_ddl_3"

        # Clean up
        mysql_backend.execute(*DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql())

        create = CreateTableStatement(
            dialect=dialect,
            table=Table(dialect, table_name),
            columns=[
                ColumnDefinition(dialect,
                    "id"[0],
                    TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[0],
                    constraints=[
                        ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect)),
                        ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                    ],
                 attributes=TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[1]),
                ColumnDefinition(
                    dialect,
                    "ts",
                    TimestampType(dialect, 6),
                    constraints=[
                        # A DEFAULT position accepts no bind parameters, so the
                        # precision literal is composed inline (core §4.3): the
                        # node's factory takes the expression as-is, and only a
                        # bind-inlined tree survives format_default_value_clause.
                        ColumnConstraint(dialect, branch=ColumnDefaultConstraint(
                            dialect, current_timestamp(dialect, Parameter(dialect, 6, inline=True)))),
                    ],
                ),
            ],
            if_not_exists=True,
        )
        sql, params = create.to_sql()
        assert "CURRENT_TIMESTAMP(6)" in sql

        try:
            mysql_backend.execute(sql, params)
            # Verify table was created
            cols = mysql_backend.introspector.list_columns(table_name)
            col_names = [c.name for c in cols]
            assert "ts" in col_names
        finally:
            mysql_backend.execute(*DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql())


class TestAsyncNiladicSelectContext:
    """Async niladic function tests in SELECT context against real MySQL."""

    @pytest.mark.asyncio
    async def test_async_select_current_timestamp_niladic(self, async_mysql_backend):
        """SELECT CURRENT_TIMESTAMP (niladic) works in MySQL (async)."""
        query = QueryStatement(
            dialect=async_mysql_backend.dialect,
            select=[current_timestamp(async_mysql_backend.dialect)],
        )
        sql, params = query.to_sql()
        assert sql == "SELECT CURRENT_TIMESTAMP"
        result = await async_mysql_backend.execute(sql, params, options=DQL_OPTIONS)
        assert result.data is not None
        assert len(result.data) == 1


class TestAsyncNiladicDDLContext:
    """Async niladic function tests in DDL DEFAULT context against real MySQL."""

    @pytest.mark.asyncio
    async def test_async_ddl_default_current_timestamp_niladic(self, async_mysql_backend):
        """DEFAULT CURRENT_TIMESTAMP (niladic) works in MySQL DDL (async)."""
        dialect = async_mysql_backend.dialect
        table_name = "test_async_niladic_ddl_1"

        # Clean up
        await async_mysql_backend.execute(
            *DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql()
        )

        create = CreateTableStatement(
            dialect=dialect,
            table=Table(dialect, table_name),
            columns=[
                ColumnDefinition(dialect, 
                    "id"[0],
                    TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[0],
                    constraints=[
                        ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect)),
                        ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                    ],
                 attributes=TableMigrationManager.integer_auto_increment_parts(dialect, IntegerType(dialect))[1]),
                ColumnDefinition(
                    dialect,
                    "ts",
                    TimestampType(dialect=dialect),
                    constraints=[
                        ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, current_timestamp(dialect))),
                    ],
                ),
            ],
            if_not_exists=True,
        )
        sql, params = create.to_sql()

        try:
            await async_mysql_backend.execute(sql, params)
            cols = await async_mysql_backend.introspector.list_columns(table_name)
            col_names = [c.name for c in cols]
            assert "ts" in col_names
        finally:
            await async_mysql_backend.execute(
                *DropTableStatement(dialect=dialect, table=Table(dialect, table_name), if_exists=True).to_sql()
            )
