# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/ddl/test_mysql_migration_ddl.py
"""Construct tests for MySQL migration-facing DDL additions."""

import pytest

from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.impl.mysql.expression.ddl import (
    AlterTableStatement,
    MySQLAlterTableConvertToCharsetStatement,
    MySQLAlterTableOptionsStatement,
    MySQLAlterTableStatement,
    MySQLCreateSpatialIndexStatement,
    MySQLCreateVectorIndexStatement,
    MySQLCreateFunctionStatement,
    MySQLDropFunctionStatement,
    MySQLCreateProcedureStatement,
    MySQLDropProcedureStatement,
    MySQLCreateJsonDualityViewStatement,
    MySQLDropJsonDualityViewStatement,
    MySQLRenameIndexAction,
)


class TestMySQLMigrationDDLExports:
    def test_ddl_module_exports_migration_symbols(self):
        # smoke: names imported above are the intended migration surface
        assert MySQLRenameIndexAction is not None
        assert MySQLAlterTableConvertToCharsetStatement is not None
        assert MySQLCreateSpatialIndexStatement is not None
        assert MySQLCreateVectorIndexStatement is not None
        assert MySQLCreateFunctionStatement is not None
        assert MySQLDropFunctionStatement is not None
        assert MySQLCreateProcedureStatement is not None
        assert MySQLDropProcedureStatement is not None
        assert MySQLCreateJsonDualityViewStatement is not None
        assert MySQLDropJsonDualityViewStatement is not None


class TestMySQLRenameIndexAction:
    def test_rename_index_action_renders(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = MySQLRenameIndexAction(dialect, "old_idx", "new_idx")
        sql, params = action.to_sql()
        assert sql == "RENAME INDEX `old_idx` TO `new_idx`"
        assert params == ()

    def test_rename_index_in_alter_table(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        stmt = AlterTableStatement(
            dialect,
            Table(dialect, "users"),
            MySQLRenameIndexAction(dialect, "idx_old", "idx_new"),
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `users` RENAME INDEX `idx_old` TO `idx_new`"
        assert params == ()

    def test_rename_index_with_algorithm_lock_wrapper(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        stmt = MySQLAlterTableStatement(
            dialect,
            Table(dialect, "users"),
            MySQLRenameIndexAction(dialect, "idx_old", "idx_new"),
            algorithm="INPLACE",
            lock="NONE",
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `users` ALGORITHM=INPLACE, LOCK=NONE, RENAME INDEX `idx_old` TO `idx_new`"
        assert params == ()

    def test_rename_index_gated_before_5_7(self):
        dialect = MySQLDialect(version=(5, 6, 0))
        action = MySQLRenameIndexAction(dialect, "old_idx", "new_idx")
        with pytest.raises(UnsupportedFeatureError, match="RENAME INDEX"):
            action.to_sql()

    def test_supports_rename_index_capability(self):
        assert MySQLDialect(version=(5, 6, 51)).supports_rename_index() is False
        assert MySQLDialect(version=(5, 7, 0)).supports_rename_index() is True
        assert MySQLDialect(version=(8, 0, 0)).supports_rename_index() is True


class TestMySQLAlterTableConvertToCharset:
    def test_convert_to_charset_renders(self):
        dialect = MySQLDialect()
        stmt = MySQLAlterTableConvertToCharsetStatement(
            dialect, "users", charset="utf8mb4"
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `users` CONVERT TO CHARACTER SET utf8mb4"
        assert params == ()

    def test_convert_to_charset_with_collation(self):
        dialect = MySQLDialect()
        stmt = MySQLAlterTableConvertToCharsetStatement(
            dialect,
            "users",
            charset="utf8mb4",
            collate="utf8mb4_unicode_ci",
        )
        sql, params = stmt.to_sql()
        assert sql == (
            "ALTER TABLE `users` CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        assert params == ()

    def test_convert_to_charset_with_database(self):
        dialect = MySQLDialect()
        stmt = MySQLAlterTableConvertToCharsetStatement(
            dialect,
            "users",
            charset="utf8mb4",
            database="app",
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `app`.`users` CONVERT TO CHARACTER SET utf8mb4"
        assert params == ()

    def test_convert_to_charset_rejects_empty_table(self):
        dialect = MySQLDialect()
        stmt = MySQLAlterTableConvertToCharsetStatement(dialect, "", charset="utf8mb4")
        with pytest.raises(ValueError, match="non-empty table name"):
            stmt.to_sql()
