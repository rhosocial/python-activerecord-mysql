# src/rhosocial/activerecord/backend/impl/mysql/mixins/index.py
"""MySQL standalone index DDL: ``CREATE INDEX ... (columns) USING type``.

The shared formatter places ``USING <type>`` between the table name and the
column list (PostgreSQL's spelling). MySQL's grammar puts the clause in
``index_option``, after the key parts, so the same expression would format a
statement the server refuses. This mixin owns that one difference; the
capability switches and every other index statement stay with the core mixin.
"""

from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.expression.bases import ToSQLProtocol
from rhosocial.activerecord.backend.expression.objects import Index, Table

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.expression.statements import (
        CreateIndexStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLRenameIndexAction,
    )


class MySQLIndexMixin:
    """MySQL's ``CREATE INDEX`` formatter and its index-type switch."""

    #: The module holds a capability switch plus its formatter, so it is a
    #: container rather than one gate.
    __capability_kind__ = "container"

    def supports_index_type(self) -> bool:
        """Whether ``CREATE INDEX ... USING <type>`` is supported.

        MySQL accepts the clause on every version; whether the engine honors
        the requested type (see ``HASH``) is a separate runtime question.
        """
        return True

    def supports_rename_index(self) -> bool:
        """Whether ``ALTER TABLE ... RENAME INDEX`` is supported.

        MySQL 5.7+ supports renaming an index in place.
        """
        return self.version_at_least((5, 7, 0))

    def format_create_index_statement(self, expr: "CreateIndexStatement") -> Tuple[str, tuple]:
        """Format ``CREATE INDEX`` with MySQL's ``USING`` placement.

        The index name is formatted through ``format_create_index_name``: an
        index is created inside its table's schema, and MySQL has no schema
        qualifier on the index name of ``CREATE INDEX``, so a schema the
        caller put on the index is either carried by ``ON <table>`` or
        refused.

        Args:
            expr: CreateIndexStatement carrying the index definition.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            TypeError: ``index`` is not an Index or ``table`` is not a Table.
            UnsupportedFeatureError: The expression asks for an option MySQL's
                grammar does not carry, or carries a schema this position
                cannot express.
        """
        if not isinstance(expr.index, Index):
            raise TypeError(
                f"CreateIndexStatement.index must be an Index, " f"got {type(expr.index).__name__}"
            )
        if not isinstance(expr.table, Table):
            raise TypeError(
                f"CreateIndexStatement.table must be a Table, " f"got {type(expr.table).__name__}"
            )

        all_params = []
        parts = ["CREATE"]
        if expr.unique:
            self.validate_create_index_unique_supported(expr)
            parts.append("UNIQUE")
        parts.append("INDEX")

        if expr.concurrent:
            self.validate_create_index_concurrent_supported(expr)
            parts.append("CONCURRENTLY")
        if expr.if_not_exists:
            self.validate_create_index_if_not_exists_supported(expr)
            parts.append("IF NOT EXISTS")

        parts.append(self.format_create_index_name(expr))
        parts.append("ON")
        parts.append(expr.table.to_sql()[0])

        col_parts = []
        for col in expr.columns:
            if isinstance(col, ToSQLProtocol):
                col_sql, col_params = col.to_sql()
                col_parts.append(col_sql)
                all_params.extend(col_params)
            else:
                col_parts.append(self.format_identifier(str(col)))
        parts.append(f"({', '.join(col_parts)})")

        # MySQL spells the index type after the key parts (index_option), not
        # between the table and the columns as PostgreSQL does.
        if expr.index_type:
            self.validate_create_index_type_supported(expr)
            parts.append(f"USING {expr.index_type}")

        if expr.include:
            self.validate_create_index_include_supported(expr)
            include_cols = ", ".join(self.format_identifier(c) for c in expr.include)
            parts.append(f"INCLUDE ({include_cols})")

        if expr.where:
            self.validate_create_index_partial_supported(expr)
            where_sql, where_params = expr.where.to_sql()
            parts.append(f"WHERE {where_sql}")
            all_params.extend(where_params)

        if expr.tablespace:
            self.validate_create_index_tablespace_supported(expr)
            parts.append(f"TABLESPACE {self.format_identifier(expr.tablespace)}")

        return " ".join(parts), tuple(all_params)

    def format_mysql_rename_index_action(self, expr: "MySQLRenameIndexAction") -> Tuple[str, tuple]:
        """Format ``RENAME INDEX old_name TO new_name`` alter action.

        MySQL 5.7+ supports this as an ALTER TABLE action.
        """
        from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
        from rhosocial.activerecord.backend.impl.mysql.expression.statements.alter_index import (
            MySQLRenameIndexAction,
        )

        if not isinstance(expr, MySQLRenameIndexAction):
            raise TypeError(
                f"format_mysql_rename_index_action expects MySQLRenameIndexAction, got {type(expr).__name__}"
            )
        if not self.supports_rename_index():
            raise UnsupportedFeatureError(
                self.name,
                "ALTER TABLE RENAME INDEX",
                "RENAME INDEX requires MySQL 5.7 or later.",
            )
        old_sql = self.format_identifier(expr.old_name)
        new_sql = self.format_identifier(expr.new_name)
        return f"RENAME INDEX {old_sql} TO {new_sql}", ()


__all__ = ["MySQLIndexMixin"]
