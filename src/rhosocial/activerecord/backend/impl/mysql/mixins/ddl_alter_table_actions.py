# src/rhosocial/activerecord/backend/impl/mysql/mixins/ddl_alter_table_actions.py
"""MySQL ALTER TABLE misc actions formatting.

Formatting niche alter-specification actions owned by this backend:
ORDER BY, FORCE, DISCARD TABLESPACE, IMPORT TABLESPACE.
"""

from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.expression.bases import ToSQLProtocol

from ..expression.statements.alter_table_actions import (
    MySQLAlterTableDiscardTablespaceAction,
    MySQLAlterTableForceAction,
    MySQLAlterTableImportTablespaceAction,
    MySQLAlterTableOrderByAction,
)

if TYPE_CHECKING:  # pragma: no cover
    pass


class MySQLAlterTableActionsMixin:
    """Formatter for MySQL niche ALTER TABLE actions."""

    #: A single formatter aggregate with no capability probes.
    __capability_kind__ = "container"

    def format_mysql_alter_table_order_by_action(
        self, expr: "MySQLAlterTableOrderByAction"
    ) -> Tuple[str, tuple]:
        """Format ``ORDER BY col1 [, col2] ...`` alter action."""
        if not isinstance(expr, MySQLAlterTableOrderByAction):
            raise TypeError(
                "format_mysql_alter_table_order_by_action expects "
                f"MySQLAlterTableOrderByAction, got {type(expr).__name__}"
            )
        columns = expr.columns
        if not isinstance(columns, (list, tuple)) or len(columns) == 0:
            raise ValueError(
                "ALTER TABLE ORDER BY requires a non-empty sequence of column names"
            )
        parts = []
        params = []
        for col in columns:
            if isinstance(col, str):
                name = col.strip()
                if not name:
                    raise ValueError("ALTER TABLE ORDER BY column name must not be empty")
                parts.append(self.format_identifier(name))
            elif isinstance(col, ToSQLProtocol):
                col_sql, col_params = col.to_sql()
                parts.append(col_sql)
                params.extend(col_params)
            else:
                raise TypeError(
                    "ALTER TABLE ORDER BY column must be a str or SQL expression, "
                    f"got {type(col).__name__}"
                )
        return f"ORDER BY {', '.join(parts)}", tuple(params)

    def format_mysql_alter_table_force_action(
        self, expr: "MySQLAlterTableForceAction"
    ) -> Tuple[str, tuple]:
        """Format ``FORCE`` alter action."""
        if not isinstance(expr, MySQLAlterTableForceAction):
            raise TypeError(
                "format_mysql_alter_table_force_action expects "
                f"MySQLAlterTableForceAction, got {type(expr).__name__}"
            )
        return "FORCE", ()

    def format_mysql_alter_table_discard_tablespace_action(
        self, expr: "MySQLAlterTableDiscardTablespaceAction"
    ) -> Tuple[str, tuple]:
        """Format ``DISCARD TABLESPACE`` alter action."""
        if not isinstance(expr, MySQLAlterTableDiscardTablespaceAction):
            raise TypeError(
                "format_mysql_alter_table_discard_tablespace_action expects "
                f"MySQLAlterTableDiscardTablespaceAction, got {type(expr).__name__}"
            )
        return "DISCARD TABLESPACE", ()

    def format_mysql_alter_table_import_tablespace_action(
        self, expr: "MySQLAlterTableImportTablespaceAction"
    ) -> Tuple[str, tuple]:
        """Format ``IMPORT TABLESPACE`` alter action."""
        if not isinstance(expr, MySQLAlterTableImportTablespaceAction):
            raise TypeError(
                "format_mysql_alter_table_import_tablespace_action expects "
                f"MySQLAlterTableImportTablespaceAction, got {type(expr).__name__}"
            )
        return "IMPORT TABLESPACE", ()


__all__ = ["MySQLAlterTableActionsMixin"]
