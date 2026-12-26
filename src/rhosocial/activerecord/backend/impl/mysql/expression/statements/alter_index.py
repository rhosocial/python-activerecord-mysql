# src/rhosocial/activerecord/backend/impl/mysql/expression/statements/alter_index.py
"""MySQL-specific ALTER TABLE index actions."""

from typing import TYPE_CHECKING

from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AlterTableAction,
)

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.dialect import SQLDialectBase


__all__ = ["MySQLRenameIndexAction"]


class MySQLRenameIndexAction(AlterTableAction):
    """``ALTER TABLE ... RENAME INDEX old_name TO new_name`` (MySQL 5.7+).

    This is MySQL-specific: core has no generic rename-index alter action.
    The action renders only the action fragment; the enclosing
    ``ALTER TABLE <table>`` is rendered by the alter-table statement.
    """

    # No core AlterTableActionType member exists for RENAME INDEX; keep a plain
    # string marker. Dispatch uses format_method, not action_type.
    action_type = "RENAME INDEX"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        old_name: str,
        new_name: str,
    ) -> None:
        super().__init__(dialect)
        self.old_name = old_name
        self.new_name = new_name

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this action."""
        return "format_mysql_rename_index_action"
