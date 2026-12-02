# src/rhosocial/activerecord/backend/impl/mysql/mixins/column.py
from typing import Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.statements import (
        ChangeColumnAction,
        ModifyColumnAction,
    )


class MySQLModifyColumnMixin:
    """MySQL MODIFY COLUMN and CHANGE COLUMN mixin."""

    #: MODIFY and CHANGE are two independent spellings, each answered by its
    #: own probe; there is no group-level switch.
    __capability_gate__ = False

    def supports_modify_column(self) -> bool:
        return True

    def supports_change_column(self) -> bool:
        return True

    def format_modify_column_action(self, expr: "ModifyColumnAction") -> Tuple[str, tuple]:
        """Format MODIFY COLUMN action for ALTER TABLE."""
        col_sql, col_params = self.format_column_definition(expr.column)
        sql = f"MODIFY COLUMN {col_sql}"
        if expr.after_column:
            sql += f" AFTER {self.format_identifier(expr.after_column)}"
        elif expr.first:
            sql += " FIRST"
        return sql, col_params

    def format_change_column_action(self, expr: "ChangeColumnAction") -> Tuple[str, tuple]:
        """Format CHANGE COLUMN action for ALTER TABLE."""
        col_sql, col_params = self.format_column_definition(expr.column)
        sql = f"CHANGE COLUMN {self.format_identifier(expr.old_name)} {col_sql}"
        if expr.after_column:
            sql += f" AFTER {self.format_identifier(expr.after_column)}"
        elif expr.first:
            sql += " FIRST"
        return sql, col_params
