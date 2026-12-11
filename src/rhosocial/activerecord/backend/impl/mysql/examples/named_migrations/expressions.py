# src/rhosocial/activerecord/backend/impl/mysql/examples/named_migrations/expressions.py
"""
DDL named expression functions for MySQL migration examples.

Each function receives a *dialect* and returns a DDL expression object.
These are the building blocks used by NamedMigration up()/down() methods.
"""
from rhosocial.activerecord.migration.manager import TableMigrationManager  # noqa: E402

from rhosocial.activerecord.backend.expression.statements.ddl_table import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnPrimaryKeyConstraint,
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.impl.mysql.expression.types.types import (
    MySQLIntType,
    MySQLTextType,
)
from rhosocial.activerecord.backend.expression.objects import Table


def create_users_table(dialect):
    """CREATE TABLE users (id INT PRIMARY KEY AUTO_INCREMENT, name TEXT, email TEXT)."""
    return CreateTableStatement(
        dialect,
        table=Table(dialect, "users"),
        columns=[
            ColumnDefinition(
                dialect,
                "id"[0],
                TableMigrationManager.integer_auto_increment_parts(None, MySQLIntType(dialect))[0],
                constraints=[
                    ColumnConstraint(
    None,
    branch=ColumnPrimaryKeyConstraint(None)
),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, MySQLIntType(dialect))[1]),
            ColumnDefinition(dialect, "name", MySQLTextType(dialect)),
            ColumnDefinition(dialect, "email", MySQLTextType(dialect)),
        ],
    )


def drop_users_table(dialect):
    """DROP TABLE IF EXISTS users."""
    return DropTableStatement(dialect, table=Table(dialect, "users"), if_exists=True)


def create_posts_table(dialect):
    """CREATE TABLE posts (id INT PRIMARY KEY AUTO_INCREMENT, title TEXT, user_id INT)."""
    return CreateTableStatement(
        dialect,
        table=Table(dialect, "posts"),
        columns=[
            ColumnDefinition(
                dialect,
                "id"[0],
                TableMigrationManager.integer_auto_increment_parts(None, MySQLIntType(dialect))[0],
                constraints=[
                    ColumnConstraint(
    None,
    branch=ColumnPrimaryKeyConstraint(None)
),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, MySQLIntType(dialect))[1]),
            ColumnDefinition(dialect, "title", MySQLTextType(dialect)),
            ColumnDefinition(dialect, "user_id", MySQLIntType(dialect)),
        ],
    )


def drop_posts_table(dialect):
    """DROP TABLE IF EXISTS posts."""
    return DropTableStatement(dialect, table=Table(dialect, "posts"), if_exists=True)


def create_custom_table(dialect, table_name: str = "custom_table"):
    """CREATE TABLE <table_name> (id INT PRIMARY KEY AUTO_INCREMENT, value TEXT).

    This expression accepts an extra ``table_name`` parameter, allowing
    the migration to control the target table name at runtime.
    """
    return CreateTableStatement(
        dialect,
        table=Table(dialect, table_name),
        columns=[
            ColumnDefinition(
                dialect,
                "id"[0],
                TableMigrationManager.integer_auto_increment_parts(None, MySQLIntType(dialect))[0],
                constraints=[
                    ColumnConstraint(
    None,
    branch=ColumnPrimaryKeyConstraint(None)
),
                ],
             attributes=TableMigrationManager.integer_auto_increment_parts(None, MySQLIntType(dialect))[1]),
            ColumnDefinition(dialect, "value", MySQLTextType(dialect)),
        ],
    )


def drop_custom_table(dialect, table_name: str = "custom_table"):
    """DROP TABLE IF EXISTS <table_name>."""
    return DropTableStatement(dialect, table=Table(dialect, table_name), if_exists=True)