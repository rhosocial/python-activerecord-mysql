# src/rhosocial/activerecord/backend/impl/mysql/expression/statements/alter_table_actions.py
"""MySQL-specific ALTER TABLE misc actions.

Covers niche but valid MySQL ``ALTER TABLE`` alter-specifications that have no
core action equivalent:

* ``ORDER BY col1 [, col2] ...`` -- reorder table rows physically (niche;
  mainly meaningful for MyISAM; accepted by MySQL).
* ``FORCE`` -- rebuild the table as if engine/charset/collation were unchanged.
* ``DISCARD TABLESPACE`` / ``IMPORT TABLESPACE`` -- InnoDB tablespace
  discard/import.

These are actions (fragments) rendered inside an ``ALTER TABLE <table> ...``
statement, same as other ``AlterTableAction`` subclasses.
"""

from typing import TYPE_CHECKING, Sequence

from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AlterTableAction,
)

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.dialect import SQLDialectBase


__all__ = [
    "MySQLAlterTableOrderByAction",
    "MySQLAlterTableForceAction",
    "MySQLAlterTableDiscardTablespaceAction",
    "MySQLAlterTableImportTablespaceAction",
]


class MySQLAlterTableOrderByAction(AlterTableAction):
    """``ALTER TABLE ... ORDER BY col1 [, col2] ...`` (MySQL).

    Reorders table rows physically by the given column names. This is a niche
    option (meaningful mainly for MyISAM; InnoDB ignores the ordering) but it is
    valid MySQL syntax.

    Args:
        dialect: SQL dialect.
        columns: Column names to order by, in order.
    """

    # No core AlterTableActionType member exists for ORDER BY; keep a plain
    # string marker. Dispatch uses format_method, not action_type.
    action_type = "ORDER BY"

    def __init__(
        self,
        dialect: "SQLDialectBase" = None,
        columns: Sequence[str] = (),
    ) -> None:
        super().__init__(dialect)
        self.columns = list(columns)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this action."""
        return "format_mysql_alter_table_order_by_action"


class MySQLAlterTableForceAction(AlterTableAction):
    """``ALTER TABLE ... FORCE`` (MySQL).

    Rebuilds the table as though its storage engine, character set, and
    collation were unchanged. Useful to reclaim space or rebuild a table.
    """

    # No core AlterTableActionType member exists for FORCE; keep a plain
    # string marker. Dispatch uses format_method, not action_type.
    action_type = "FORCE"

    def __init__(self, dialect: "SQLDialectBase" = None) -> None:
        super().__init__(dialect)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this action."""
        return "format_mysql_alter_table_force_action"


class MySQLAlterTableDiscardTablespaceAction(AlterTableAction):
    """``ALTER TABLE ... DISCARD TABLESPACE`` (MySQL/InnoDB).

    Discards an InnoDB table's tablespace file. Used as part of tablespace
    import/export workflows.
    """

    # No core AlterTableActionType member exists for DISCARD TABLESPACE; keep a
    # plain string marker. Dispatch uses format_method, not action_type.
    action_type = "DISCARD TABLESPACE"

    def __init__(self, dialect: "SQLDialectBase" = None) -> None:
        super().__init__(dialect)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this action."""
        return "format_mysql_alter_table_discard_tablespace_action"


class MySQLAlterTableImportTablespaceAction(AlterTableAction):
    """``ALTER TABLE ... IMPORT TABLESPACE`` (MySQL/InnoDB).

    Imports an InnoDB table's tablespace file previously discarded/exported.
    """

    # No core AlterTableActionType member exists for IMPORT TABLESPACE; keep a
    # plain string marker. Dispatch uses format_method, not action_type.
    action_type = "IMPORT TABLESPACE"

    def __init__(self, dialect: "SQLDialectBase" = None) -> None:
        super().__init__(dialect)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this action."""
        return "format_mysql_alter_table_import_tablespace_action"
