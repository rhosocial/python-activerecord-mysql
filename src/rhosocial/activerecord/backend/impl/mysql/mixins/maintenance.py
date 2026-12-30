# src/rhosocial/activerecord/backend/impl/mysql/mixins/maintenance.py
from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLAnalyzeTableStatement,
        MySQLChecksumTableStatement,
        MySQLCheckTableStatement,
        MySQLOptimizeTableStatement,
        MySQLRepairTableStatement,
    )


class MySQLMaintenanceMixin:
    """MySQL whole-table maintenance statement support.

    Implements ANALYZE / CHECK / CHECKSUM / OPTIMIZE / REPAIR TABLE,
    distinct from the partition-level variants in MySQLPartitionMixin.

    Each table is a schema object, so a qualified name is a property of the
    object the caller created rather than a string the dialect has to re-split:
    ``ANALYZE TABLE ``db`.`users` `` comes from
    ``Table(dialect, "users", catalog_name="db")``.
    """

    #: ANALYZE / CHECK / CHECKSUM / OPTIMIZE / REPAIR are five statements with
    #: five probes; this module aggregates them.
    __capability_kind__ = "container"

    def supports_analyze_table(self) -> bool:
        return True

    def supports_check_table(self) -> bool:
        return True

    def supports_checksum_table(self) -> bool:
        return True

    def supports_optimize_table(self) -> bool:
        return True

    def supports_repair_table(self) -> bool:
        return True

    def _supports_operation(self, operation: str) -> bool:
        """Whether this dialect has a support gate for a maintenance keyword.

        The gate is keyed on the node's own ``operation``: a keyword with no
        probe is unsupported rather than formatted as the statement whose
        formatter happened to receive it.
        """
        if operation == "ANALYZE":
            return self.supports_analyze_table()
        if operation == "CHECK":
            return self.supports_check_table()
        if operation == "CHECKSUM":
            return self.supports_checksum_table()
        if operation == "OPTIMIZE":
            return self.supports_optimize_table()
        if operation == "REPAIR":
            return self.supports_repair_table()
        return False

    def format_mysql_analyze_table_statement(
        self,
        expr: "MySQLAnalyzeTableStatement",
    ) -> Tuple[str, tuple]:
        """Format ``ANALYZE TABLE``.

        The support gate is keyed on the node's own ``operation`` so an
        unknown keyword dispatched here still fails as an unsupported feature
        rather than formatting an unrelated statement.
        """
        expr.validate(strict=self.strict_validation)
        operation = expr.operation
        if not self._supports_operation(operation):
            raise UnsupportedFeatureError(self.name, f"{operation} TABLE")

        parts = ["ANALYZE TABLE"]
        if expr.no_write_to_binlog.value:
            parts.append(expr.no_write_to_binlog.value)
        table_parts = [table.to_sql()[0] for table in expr.tables]
        parts.append(", ".join(table_parts))
        return " ".join(parts), ()

    def format_mysql_optimize_table_statement(
        self,
        expr: "MySQLOptimizeTableStatement",
    ) -> Tuple[str, tuple]:
        """Format ``OPTIMIZE TABLE``.

        The support gate is keyed on the node's own ``operation`` so an
        unknown keyword dispatched here still fails as an unsupported feature
        rather than formatting an unrelated statement.
        """
        expr.validate(strict=self.strict_validation)
        operation = expr.operation
        if not self._supports_operation(operation):
            raise UnsupportedFeatureError(self.name, f"{operation} TABLE")

        parts = ["OPTIMIZE TABLE"]
        if expr.no_write_to_binlog.value:
            parts.append(expr.no_write_to_binlog.value)
        table_parts = [table.to_sql()[0] for table in expr.tables]
        parts.append(", ".join(table_parts))
        return " ".join(parts), ()

    def format_mysql_check_table_statement(
        self,
        expr: "MySQLCheckTableStatement",
    ) -> Tuple[str, tuple]:
        """Format ``CHECK TABLE`` with its optional modes.

        The support gate is keyed on the node's own ``operation`` so an
        unknown keyword dispatched here still fails as an unsupported feature
        rather than formatting an unrelated statement.
        """
        expr.validate(strict=self.strict_validation)
        operation = expr.operation
        if not self._supports_operation(operation):
            raise UnsupportedFeatureError(self.name, f"{operation} TABLE")

        parts = ["CHECK TABLE"]
        if expr.no_write_to_binlog.value:
            parts.append(expr.no_write_to_binlog.value)
        table_parts = [table.to_sql()[0] for table in expr.tables]
        parts.append(", ".join(table_parts))
        if expr.options:
            parts.append(" ".join(option.value for option in expr.options))
        return " ".join(parts), ()

    def format_mysql_checksum_table_statement(
        self,
        expr: "MySQLChecksumTableStatement",
    ) -> Tuple[str, tuple]:
        """Format ``CHECKSUM TABLE`` with its optional mode.

        The support gate is keyed on the node's own ``operation`` so an
        unknown keyword dispatched here still fails as an unsupported feature
        rather than formatting an unrelated statement.
        """
        expr.validate(strict=self.strict_validation)
        operation = expr.operation
        if not self._supports_operation(operation):
            raise UnsupportedFeatureError(self.name, f"{operation} TABLE")

        parts = ["CHECKSUM TABLE"]
        if expr.no_write_to_binlog.value:
            parts.append(expr.no_write_to_binlog.value)
        table_parts = [table.to_sql()[0] for table in expr.tables]
        parts.append(", ".join(table_parts))
        if expr.option:
            parts.append(expr.option.value)
        return " ".join(parts), ()

    def format_mysql_repair_table_statement(
        self,
        expr: "MySQLRepairTableStatement",
    ) -> Tuple[str, tuple]:
        """Format ``REPAIR TABLE`` with its optional modes.

        The support gate is keyed on the node's own ``operation`` so an
        unknown keyword dispatched here still fails as an unsupported feature
        rather than formatting an unrelated statement.
        """
        expr.validate(strict=self.strict_validation)
        operation = expr.operation
        if not self._supports_operation(operation):
            raise UnsupportedFeatureError(self.name, f"{operation} TABLE")

        parts = ["REPAIR TABLE"]
        if expr.no_write_to_binlog.value:
            parts.append(expr.no_write_to_binlog.value)
        table_parts = [table.to_sql()[0] for table in expr.tables]
        parts.append(", ".join(table_parts))
        if expr.options:
            parts.append(" ".join(option.value for option in expr.options))
        return " ".join(parts), ()
