# src/rhosocial/activerecord/backend/impl/mysql/mixins/ddl_database.py
"""MySQL database DDL mixin."""
from __future__ import annotations

from typing import Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Database

from .object_kind import require_kind

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.statements import (
        AlterDatabaseStatement,
        CreateDatabaseStatement,
        DropDatabaseStatement,
    )


class MySQLDatabaseMixin:
    """MySQL database DDL support.

    MySQL's CREATE SCHEMA is synonymous with CREATE DATABASE.
    """

    #: Databases are one capability question; the switch whose stem spells the
    #: group is ``supports_database``.
    __capability_gate__ = True
    __capability_group__ = "database"

    def supports_database(self) -> bool:
        return True

    def validate_database_gate(self, expr: object) -> bool:
        """One check: the dialect supports databases. Returns True or raises."""
        if not self.supports_database():
            raise UnsupportedFeatureError(self.name, "databases")
        return True

    def supports_create_database(self) -> bool:
        return True

    def supports_drop_database(self) -> bool:
        return True

    def supports_alter_database(self) -> bool:
        return True

    # One-check validator mirroring core's AlterDatabaseMixin: returns True or
    # raises the same UnsupportedFeatureError as core.

    def validate_alter_database_supported(self, expr: "AlterDatabaseStatement") -> bool:
        """One check: ALTER DATABASE is supported. Returns True or raises."""
        if not self.supports_alter_database():
            raise UnsupportedFeatureError(
                self.name, "ALTER DATABASE",
                f"{self.name} does not support ALTER DATABASE."
            )
        return True

    def supports_database_if_not_exists(self) -> bool:
        return True

    def supports_database_if_exists(self) -> bool:
        return True

    def supports_database_encoding(self) -> bool:
        """MySQL supports CHARACTER SET."""
        return True

    def supports_database_collation(self) -> bool:
        """MySQL supports COLLATE."""
        return True

    def format_create_database_statement(
        self, expr: CreateDatabaseStatement
    ) -> Tuple[str, tuple]:
        """Format ``CREATE DATABASE``.

        Raises:
            TypeError: ``expr.database`` is not a
                :class:`~rhosocial.activerecord.backend.expression.objects.Database`.
                Another object kind would have had its own name formatted as the
                database's -- ``CREATE DATABASE `users``` is a well-formed
                statement addressing something else.
        """
        require_kind(expr.database, Database, "CreateDatabaseStatement.database")
        self.validate_database_gate(expr)
        parts = ["CREATE DATABASE"]
        if expr.if_not_exists:
            parts.append("IF NOT EXISTS")
        parts.append(expr.database.to_sql()[0])
        if expr.encoding:
            parts.append(f"CHARACTER SET {expr.encoding}")
        if expr.collation:
            parts.append(f"COLLATE {expr.collation}")
        return " ".join(parts), ()

    def format_drop_database_statement(
        self, expr: DropDatabaseStatement
    ) -> Tuple[str, tuple]:
        """Format ``DROP DATABASE``.

        Raises:
            TypeError: ``expr.database`` is not a Database; another object kind
                would be named as the database's.
        """
        require_kind(expr.database, Database, "DropDatabaseStatement.database")
        self.validate_database_gate(expr)
        parts = ["DROP DATABASE"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.database.to_sql()[0])
        return " ".join(parts), ()

    def format_alter_database_statement(
        self, expr: AlterDatabaseStatement
    ) -> Tuple[str, tuple]:
        """Format ``ALTER DATABASE``.

        Raises:
            TypeError: ``expr.database`` is not a Database; another object kind
                would be named as the database's.
        """
        from rhosocial.activerecord.backend.expression.statements import AlterDatabaseAction

        require_kind(expr.database, Database, "AlterDatabaseStatement.database")
        self.validate_database_gate(expr)
        parts = ["ALTER DATABASE"]
        parts.append(expr.database.to_sql()[0])
        if expr.action == AlterDatabaseAction.CHARACTER_SET:
            parts.append(f"CHARACTER SET {expr.target}")
        elif expr.action == AlterDatabaseAction.COLLATION:
            parts.append(f"COLLATE {expr.target}")
        return " ".join(parts), ()


__all__ = ['MySQLDatabaseMixin']
