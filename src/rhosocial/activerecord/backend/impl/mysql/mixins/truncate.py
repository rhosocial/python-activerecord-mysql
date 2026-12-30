# src/rhosocial/activerecord/backend/impl/mysql/mixins/truncate.py
from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table

from .object_kind import require_kind

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.expression.statements import (
        TruncateStatement,
    )


class MySQLTruncateMixin:
    """MySQL TRUNCATE TABLE support.

    MySQL 8.0 syntax is ``TRUNCATE [TABLE] tbl_name``. Unlike PostgreSQL,
    MySQL does not support RESTART IDENTITY or CASCADE, and a successful
    TRUNCATE always resets AUTO_INCREMENT counters.
    """

    #: One capability question, one switch: ``supports_truncate``.
    __capability_gate__ = True

    def supports_truncate(self) -> bool:
        return True

    def validate_truncate_gate(self, expr: "TruncateStatement") -> bool:
        """One check: TRUNCATE TABLE is supported. Returns True or raises."""
        if not self.supports_truncate():
            raise UnsupportedFeatureError(self.name, "TRUNCATE TABLE")
        return True

    def supports_truncate_table_keyword(self) -> bool:
        return True

    def supports_truncate_restart_identity(self) -> bool:
        return False

    def supports_truncate_cascade(self) -> bool:
        return False

    def format_truncate_statement(self, expr: "TruncateStatement") -> Tuple[str, tuple]:
        """Format MySQL ``TRUNCATE [TABLE] tbl_name``.

        Raises:
            TypeError: ``expr.table`` is not a Table. TRUNCATE empties a table,
                so a View or a Sequence in that slot would be formatted as a statement
                emptying something else.
        """
        require_kind(expr.table, Table, "TruncateStatement.table")
        self.validate_truncate_gate(expr)
        if expr.restart_identity or expr.continue_identity:
            if expr.restart_identity:
                feature = "TRUNCATE ... RESTART IDENTITY"
                suggestion = "MySQL TRUNCATE always resets AUTO_INCREMENT; drop the option."
            else:
                feature = "TRUNCATE ... CONTINUE IDENTITY"
                suggestion = (
                    "MySQL TRUNCATE always resets AUTO_INCREMENT, so the "
                    "identity-continuation clause cannot be expressed; drop the option."
                )
            raise UnsupportedFeatureError(self.name, feature, suggestion=suggestion)
        if expr.cascade or expr.restrict:
            if expr.cascade:
                feature = "TRUNCATE ... CASCADE"
                suggestion = "MySQL does not support CASCADE on TRUNCATE."
            else:
                feature = "TRUNCATE ... RESTRICT"
                suggestion = "MySQL does not support RESTRICT on TRUNCATE."
            raise UnsupportedFeatureError(self.name, feature, suggestion=suggestion)
        sql = f"TRUNCATE TABLE {expr.table.to_sql()[0]}"
        return sql, ()