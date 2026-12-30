# src/rhosocial/activerecord/backend/impl/mysql/mixins/partition_maintenance.py
"""MySQL's parent-partition maintenance capabilities and formatters."""

from typing import Any, List, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.dialect.mixins import PartitionMaintenanceMixin
from rhosocial.activerecord.backend.expression.bases import BaseExpression
from rhosocial.activerecord.backend.expression.objects import Table

from .object_kind import require_kind

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
        MySQLAddPartitionExpression,
        MySQLAnalyzePartitionExpression,
        MySQLCheckPartitionExpression,
        MySQLCoalescePartitionExpression,
        MySQLDropPartitionExpression,
        MySQLExchangePartitionExpression,
        MySQLOptimizePartitionExpression,
        MySQLRebuildPartitionExpression,
        MySQLRemovePartitioningExpression,
        MySQLReorganizePartitionExpression,
        MySQLRepairPartitionExpression,
        MySQLTruncatePartitionExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLAddPartitionHelper,
        MySQLAddSubpartitionHelper,
        MySQLCoalescePartitionHelper,
        MySQLDropOldestPartitionHelper,
        MySQLReorganizePartitionHelper,
    )


class MySQLPartitionMaintenanceMixin(PartitionMaintenanceMixin):
    """MySQL's specific maintenance subset, including REORGANIZE."""

    __capability_gate__ = False

    def supports_add_partition(self) -> bool:
        return True

    def supports_drop_partition(self) -> bool:
        return True

    def supports_truncate_partition(self) -> bool:
        return True

    def supports_reorganize_partition(self) -> bool:
        return True

    def supports_attach_partition(self) -> bool:
        return False

    def supports_detach_partition(self) -> bool:
        return False

    def supports_remove_partitioning(self) -> bool:
        return True

    def supports_coalesce_partition(self) -> bool:
        return True

    def supports_exchange_partition(self) -> bool:
        return True

    def supports_exchange_partition_with_validation(self) -> bool:
        """Whether ``EXCHANGE PARTITION ... WITH VALIDATION`` is accepted.

        MySQL 5.7.0 and later accept the ``WITH VALIDATION`` clause on
        ``ALTER TABLE ... EXCHANGE PARTITION``. Earlier releases (notably
        5.6) reject it as a syntax error. See MySQL 5.7 release notes for
        "InnoDB online DDL" support of EXCHANGE PARTITION WITH VALIDATION.
        """
        return self.version_at_least((5, 7, 0))

    def supports_exchange_partition_without_validation(self) -> bool:
        """Whether ``EXCHANGE PARTITION ... WITHOUT VALIDATION`` is accepted.

        ``WITHOUT VALIDATION`` is the default validation mode of
        ``ALTER TABLE ... EXCHANGE PARTITION`` and is accepted by every MySQL
        release that has the statement at all (5.6.0 and later), so unlike
        ``WITH VALIDATION`` it has no later version boundary.
        """
        return True

    def supports_analyze_partition(self) -> bool:
        return True

    def supports_check_partition(self) -> bool:
        return True

    def supports_optimize_partition(self) -> bool:
        return True

    def supports_rebuild_partition(self) -> bool:
        return True

    def supports_repair_partition(self) -> bool:
        return True

    def format_mysql_add_partition_expression(self, expr: "MySQLAddPartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... ADD PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_add_partition():
            raise UnsupportedFeatureError(self.name, "ADD PARTITION")
        require_kind(expr.table, Table, "MySQLAddPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        params: List[Any] = list(table_params)
        partition_sql_parts = []
        for partition in expr.partitions:
            partition_sql, partition_params = self.format_partition_definition_expression(partition)
            partition_sql_parts.append(partition_sql)
            params.extend(partition_params)
        sql = f"ALTER TABLE {table_sql} ADD PARTITION ({', '.join(partition_sql_parts)})"
        return sql, tuple(params)

    def format_mysql_drop_partition_expression(self, expr: "MySQLDropPartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... DROP PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_drop_partition():
            raise UnsupportedFeatureError(self.name, "DROP PARTITION")
        require_kind(expr.table, Table, "MySQLDropPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = ", ".join(self.format_identifier(partition) for partition in expr.partitions)
        return f"ALTER TABLE {table_sql} DROP PARTITION {partitions}", tuple(table_params)

    def format_mysql_truncate_partition_expression(self, expr: "MySQLTruncatePartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... TRUNCATE PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_truncate_partition():
            raise UnsupportedFeatureError(self.name, "TRUNCATE PARTITION")
        require_kind(expr.table, Table, "MySQLTruncatePartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = ", ".join(self.format_identifier(partition) for partition in expr.partitions)
        return f"ALTER TABLE {table_sql} TRUNCATE PARTITION {partitions}", tuple(table_params)

    def format_mysql_reorganize_partition_expression(
        self,
        expr: "MySQLReorganizePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REORGANIZE PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_reorganize_partition():
            raise UnsupportedFeatureError(self.name, "REORGANIZE PARTITION")
        require_kind(
            expr.table, Table, "MySQLReorganizePartitionExpression.table"
        )
        table_sql, table_params = expr.table.to_sql()
        params: List[Any] = list(table_params)
        into_sql_parts = []
        for partition in expr.into:
            partition_sql, partition_params = self.format_partition_definition_expression(partition)
            into_sql_parts.append(partition_sql)
            params.extend(partition_params)
        partitions = expr.partitions
        partition_sql = ", ".join(self.format_identifier(name) for name in partitions)
        sql = (
            f"ALTER TABLE {table_sql} REORGANIZE PARTITION "
            f"{partition_sql} INTO ({', '.join(into_sql_parts)})"
        )
        return sql, tuple(params)

    def format_mysql_exchange_partition_expression(
        self,
        expr: "MySQLExchangePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... EXCHANGE PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` or ``expr.exchange_table`` is not a Table.
        """
        if not self.supports_exchange_partition():
            raise UnsupportedFeatureError(self.name, "EXCHANGE PARTITION")
        require_kind(expr.table, Table, "MySQLExchangePartitionExpression.table")
        require_kind(
            expr.exchange_table, Table, "MySQLExchangePartitionExpression.exchange_table"
        )
        table_sql, table_params = expr.table.to_sql()
        exchange_table_sql, exchange_table_params = expr.exchange_table.to_sql()
        if expr.with_validation:
            if not self.supports_exchange_partition_with_validation():
                raise UnsupportedFeatureError(
                    self.name,
                    "EXCHANGE PARTITION WITH VALIDATION",
                    f"{self.name} does not support EXCHANGE PARTITION WITH VALIDATION.",
                )
            validation = " WITH VALIDATION"
        elif expr.without_validation:
            if not self.supports_exchange_partition_without_validation():
                raise UnsupportedFeatureError(
                    self.name,
                    "EXCHANGE PARTITION WITHOUT VALIDATION",
                    f"{self.name} does not support EXCHANGE PARTITION WITHOUT VALIDATION.",
                )
            validation = " WITHOUT VALIDATION"
        else:
            # The server's default is WITHOUT VALIDATION; an unset pair formats
            # nothing rather than picking a spelling the caller did not ask for.
            validation = ""
        sql = (
            f"ALTER TABLE {table_sql} EXCHANGE PARTITION "
            f"{self.format_identifier(expr.partition)} WITH TABLE {exchange_table_sql}{validation}"
        )
        return sql, tuple(table_params) + tuple(exchange_table_params)

    def format_mysql_remove_partitioning_expression(
        self,
        expr: "MySQLRemovePartitioningExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REMOVE PARTITIONING.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_remove_partitioning():
            raise UnsupportedFeatureError(self.name, "REMOVE PARTITIONING")
        require_kind(
            expr.table, Table, "MySQLRemovePartitioningExpression.table"
        )
        table_sql, table_params = expr.table.to_sql()
        return f"ALTER TABLE {table_sql} REMOVE PARTITIONING", tuple(table_params)

    def format_mysql_coalesce_partition_expression(
        self,
        expr: "MySQLCoalescePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... COALESCE PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_coalesce_partition():
            raise UnsupportedFeatureError(self.name, "COALESCE PARTITION")
        require_kind(
            expr.table, Table, "MySQLCoalescePartitionExpression.table"
        )
        table_sql, table_params = expr.table.to_sql()
        return f"ALTER TABLE {table_sql} COALESCE PARTITION {expr.count}", tuple(table_params)

    def format_mysql_analyze_partition_expression(
        self,
        expr: "MySQLAnalyzePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... ANALYZE PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_analyze_partition():
            raise UnsupportedFeatureError(self.name, "ANALYZE PARTITION")
        require_kind(expr.table, Table, "MySQLAnalyzePartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        if not expr.partitions:
            raise ValueError("partitions must not be empty")
        partitions = ", ".join(
            self.format_identifier(partition) for partition in expr.partitions
        )
        return f"ALTER TABLE {table_sql} ANALYZE PARTITION {partitions}", tuple(table_params)

    def format_mysql_check_partition_expression(
        self,
        expr: "MySQLCheckPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... CHECK PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_check_partition():
            raise UnsupportedFeatureError(self.name, "CHECK PARTITION")
        require_kind(expr.table, Table, "MySQLCheckPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        if not expr.partitions:
            raise ValueError("partitions must not be empty")
        partitions = ", ".join(
            self.format_identifier(partition) for partition in expr.partitions
        )
        return f"ALTER TABLE {table_sql} CHECK PARTITION {partitions}", tuple(table_params)

    def format_mysql_optimize_partition_expression(
        self,
        expr: "MySQLOptimizePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... OPTIMIZE PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_optimize_partition():
            raise UnsupportedFeatureError(self.name, "OPTIMIZE PARTITION")
        require_kind(expr.table, Table, "MySQLOptimizePartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        if not expr.partitions:
            raise ValueError("partitions must not be empty")
        partitions = ", ".join(
            self.format_identifier(partition) for partition in expr.partitions
        )
        return f"ALTER TABLE {table_sql} OPTIMIZE PARTITION {partitions}", tuple(table_params)

    def format_mysql_rebuild_partition_expression(
        self,
        expr: "MySQLRebuildPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REBUILD PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_rebuild_partition():
            raise UnsupportedFeatureError(self.name, "REBUILD PARTITION")
        require_kind(expr.table, Table, "MySQLRebuildPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        if not expr.partitions:
            raise ValueError("partitions must not be empty")
        partitions = ", ".join(
            self.format_identifier(partition) for partition in expr.partitions
        )
        return f"ALTER TABLE {table_sql} REBUILD PARTITION {partitions}", tuple(table_params)

    def format_mysql_repair_partition_expression(
        self,
        expr: "MySQLRepairPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REPAIR PARTITION.

        Each object is checked before it is formatted because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot formats through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_repair_partition():
            raise UnsupportedFeatureError(self.name, "REPAIR PARTITION")
        require_kind(expr.table, Table, "MySQLRepairPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        if not expr.partitions:
            raise ValueError("partitions must not be empty")
        partitions = ", ".join(
            self.format_identifier(partition) for partition in expr.partitions
        )
        return f"ALTER TABLE {table_sql} REPAIR PARTITION {partitions}", tuple(table_params)

    def format_mysql_add_partition_helper(self, expr: "MySQLAddPartitionHelper") -> Tuple[str, tuple]:
        """Format a :class:`MySQLAddPartitionHelper` (generated partition names)."""
        from rhosocial.activerecord.backend.expression.statements import (
            PartitionDefinitionExpression,
        )
        from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
            MySQLAddPartitionExpression,
            MySQLPartitionValue,
        )

        partitions = []
        for value in expr.partition_values:
            name = expr.name_template.format(value=value)
            partitions.append(
                PartitionDefinitionExpression(
                    self,
                    name=name,
                    less_than=[MySQLPartitionValue(self, value)],
                )
            )
        add_expr = MySQLAddPartitionExpression(self, expr.table, partitions)
        return add_expr.to_sql()

    def format_mysql_coalesce_partition_helper(self, expr: "MySQLCoalescePartitionHelper") -> Tuple[str, tuple]:
        """Format a :class:`MySQLCoalescePartitionHelper` (with validation)."""
        from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
            MySQLCoalescePartitionExpression,
        )

        if expr.target_count >= expr.current_count:
            raise ValueError(
                f"target_count ({expr.target_count}) must be less than "
                f"current_count ({expr.current_count})"
            )
        count = expr.current_count - expr.target_count
        coalesce_expr = MySQLCoalescePartitionExpression(self, expr.table, count)
        return coalesce_expr.to_sql()

    def format_mysql_drop_oldest_partition_helper(self, expr: "MySQLDropOldestPartitionHelper") -> Tuple[str, tuple]:
        """Format a :class:`MySQLDropOldestPartitionHelper` (lexicographically oldest)."""
        from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
            MySQLDropPartitionExpression,
        )

        sorted_names = sorted(expr.partition_names)
        drop_expr = MySQLDropPartitionExpression(self, expr.table, [sorted_names[0]])
        return drop_expr.to_sql()

    def format_mysql_reorganize_partition_helper(self, expr: "MySQLReorganizePartitionHelper") -> Tuple[str, tuple]:
        """Format a :class:`MySQLReorganizePartitionHelper`."""
        from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
            MySQLReorganizePartitionExpression,
        )

        reorg_expr = MySQLReorganizePartitionExpression(self, expr.table, expr.partition, expr.into)
        return reorg_expr.to_sql()

    def format_mysql_add_subpartition_helper(self, expr: "MySQLAddSubpartitionHelper") -> Tuple[str, tuple]:
        """Format a :class:`MySQLAddSubpartitionHelper` (partition + subpartitions)."""
        from rhosocial.activerecord.backend.expression.statements import (
            PartitionDefinitionExpression,
            SubpartitionDefinitionExpression,
        )
        from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
            MySQLAddPartitionExpression,
            MySQLPartitionValue,
        )

        sub_defs = None
        if expr.subpartition_names:
            sub_defs = [SubpartitionDefinitionExpression(self, sn) for sn in expr.subpartition_names]

        kwargs = {"name": expr.partition_name, "subpartitions": sub_defs}
        if expr.less_than is not None:
            kwargs["less_than"] = [
                MySQLPartitionValue(self, v) if not isinstance(v, BaseExpression) else v
                for v in expr.less_than
            ]
        if expr.in_values is not None:
            kwargs["in_values"] = [
                MySQLPartitionValue(self, v) if not isinstance(v, BaseExpression) else v
                for v in expr.in_values
            ]

        definition = PartitionDefinitionExpression(self, **kwargs)
        add_expr = MySQLAddPartitionExpression(self, expr.table, [definition])
        return add_expr.to_sql()

__all__ = ["MySQLPartitionMaintenanceMixin"]
