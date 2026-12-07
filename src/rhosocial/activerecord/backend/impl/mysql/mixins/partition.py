# src/rhosocial/activerecord/backend/impl/mysql/mixins/partition.py
from typing import Any, List, Optional, Sequence, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.bases import BaseExpression
from rhosocial.activerecord.backend.expression.objects import Table

from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
    MYSQL_PARTITION_WORDS,
)

from .object_kind import require_kind

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.expression.statements import (
        PartitionClause,
        PartitionDefinitionExpression,
        PartitionOptionsExpression,
        SubpartitionDefinitionExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
        MySQLAddPartitionExpression,
        MySQLDropPartitionExpression,
        MySQLGetPartitionsExpression,
        MySQLPartitionByHash,
        MySQLPartitionByKey,
        MySQLPartitionByList,
        MySQLPartitionByListColumns,
        MySQLPartitionByRange,
        MySQLPartitionByRangeColumns,
        MySQLPartitionMaxValue,
        MySQLPartitionValue,
        MySQLExchangePartitionExpression,
        MySQLReorganizePartitionExpression,
        MySQLTruncatePartitionExpression,
        MySQLRemovePartitioningExpression,
        MySQLCoalescePartitionExpression,
        MySQLAnalyzePartitionExpression,
        MySQLCheckPartitionExpression,
        MySQLOptimizePartitionExpression,
        MySQLRebuildPartitionExpression,
        MySQLRepairPartitionExpression,
        MySQLSubpartitionClause,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLAddPartitionHelper,
        MySQLCoalescePartitionHelper,
        MySQLDropOldestPartitionHelper,
        MySQLReorganizePartitionHelper,
        MySQLAddSubpartitionHelper,
    )


class MySQLPartitionMixin:
    """MySQL table partitioning implementation."""

    #: Partitioning schemes, per-partition operations and metadata probing are
    #: independent questions; this module aggregates a whole DDL family.
    __capability_kind__ = "container"

    def supports_table_partitioning(self) -> bool:
        return True

    def supports_partitioned_table_creation(self) -> bool:
        return True

    def supports_range_table_partitioning(self) -> bool:
        return True

    def supports_list_table_partitioning(self) -> bool:
        return True

    def supports_hash_table_partitioning(self) -> bool:
        return True

    def supports_key_table_partitioning(self) -> bool:
        return True

    def supports_subpartitioning(self) -> bool:
        """MySQL supports ``SUBPARTITION BY {HASH|KEY}`` since 5.1."""
        return True

    def supports_range_columns_partitioning(self) -> bool:
        return True

    def supports_list_columns_partitioning(self) -> bool:
        return True

    def supports_linear_hash_partitioning(self) -> bool:
        return True

    def supports_linear_key_partitioning(self) -> bool:
        return True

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

    def supports_partition_metadata_introspection(self) -> bool:
        return True

    def supports_partition_definition_options(self) -> bool:
        return True

    def supports_partition_value_maxvalue(self) -> bool:
        return True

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

    def format_partition_clause(self, expr: "PartitionClause") -> Tuple[str, tuple]:
        """Format the clause shape ``PARTITION BY <method> (<keys>)``.

        This is the contract :class:`~...statements.ddl_partition.
        PartitionClause` declares -- method and keys, nothing else -- so it
        is all that is read here. Named partitions, ``VALUES`` boundaries
        and subpartitioning are fields the MySQL ``MySQLPartitionBy*``
        subclasses declare, and each of those classes names its own entry
        (``format_mysql_partition_by_range`` and siblings); routing a base clause
        into one of those entries used to read ``subpartition_by`` off a
        node that does not declare it.
        """
        if not self.supports_table_partitioning():
            raise UnsupportedFeatureError(self.name, "table partitioning")
        if not self.supports_partitioned_table_creation():
            raise UnsupportedFeatureError(self.name, "partitioned table creation")

        method = expr.method.upper()
        if method not in MYSQL_PARTITION_WORDS:
            raise ValueError("Invalid MySQL partition method")

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)
        return f" PARTITION BY {method} ({', '.join(key_sql_parts)})", tuple(params)

    def format_mysql_partition_by_range(self, expr: "MySQLPartitionByRange") -> Tuple[str, tuple]:
        """Format PARTITION BY RANGE with optional subpartitioning."""
        if not self.supports_range_table_partitioning():
            raise UnsupportedFeatureError(self.name, "RANGE partitioning")

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)

        sql = f" PARTITION BY RANGE ({', '.join(key_sql_parts)})"
        subpartition_by = expr.subpartition_by
        if subpartition_by is not None:
            sub_sql, sub_params = self.format_mysql_subpartition_clause(subpartition_by)
            sql = f"{sql}{sub_sql}"
            params.extend(sub_params)

        partitions = expr.partitions
        if partitions:
            partition_sql_parts = []
            for partition in partitions:
                partition_sql, partition_params = self.format_partition_definition_expression(partition)
                partition_sql_parts.append(partition_sql)
                params.extend(partition_params)
            sql = f"{sql} ({', '.join(partition_sql_parts)})"
        return sql, tuple(params)

    def format_mysql_partition_by_range_columns(self, expr: "MySQLPartitionByRangeColumns") -> Tuple[str, tuple]:
        """Format PARTITION BY RANGE COLUMNS with optional subpartitioning."""
        if not self.supports_range_columns_partitioning():
            raise UnsupportedFeatureError(self.name, "RANGE COLUMNS partitioning")

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)

        sql = f" PARTITION BY RANGE COLUMNS ({', '.join(key_sql_parts)})"
        subpartition_by = expr.subpartition_by
        if subpartition_by is not None:
            sub_sql, sub_params = self.format_mysql_subpartition_clause(subpartition_by)
            sql = f"{sql}{sub_sql}"
            params.extend(sub_params)

        partitions = expr.partitions
        if partitions:
            partition_sql_parts = []
            for partition in partitions:
                partition_sql, partition_params = self.format_partition_definition_expression(partition)
                partition_sql_parts.append(partition_sql)
                params.extend(partition_params)
            sql = f"{sql} ({', '.join(partition_sql_parts)})"
        return sql, tuple(params)

    def format_mysql_partition_by_list(self, expr: "MySQLPartitionByList") -> Tuple[str, tuple]:
        """Format PARTITION BY LIST with optional subpartitioning."""
        if not self.supports_list_table_partitioning():
            raise UnsupportedFeatureError(self.name, "LIST partitioning")

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)

        sql = f" PARTITION BY LIST ({', '.join(key_sql_parts)})"
        subpartition_by = expr.subpartition_by
        if subpartition_by is not None:
            sub_sql, sub_params = self.format_mysql_subpartition_clause(subpartition_by)
            sql = f"{sql}{sub_sql}"
            params.extend(sub_params)

        partitions = expr.partitions
        if partitions:
            partition_sql_parts = []
            for partition in partitions:
                partition_sql, partition_params = self.format_partition_definition_expression(partition)
                partition_sql_parts.append(partition_sql)
                params.extend(partition_params)
            sql = f"{sql} ({', '.join(partition_sql_parts)})"
        return sql, tuple(params)

    def format_mysql_partition_by_list_columns(self, expr: "MySQLPartitionByListColumns") -> Tuple[str, tuple]:
        """Format PARTITION BY LIST COLUMNS with optional subpartitioning."""
        if not self.supports_list_columns_partitioning():
            raise UnsupportedFeatureError(self.name, "LIST COLUMNS partitioning")

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)

        sql = f" PARTITION BY LIST COLUMNS ({', '.join(key_sql_parts)})"
        subpartition_by = expr.subpartition_by
        if subpartition_by is not None:
            sub_sql, sub_params = self.format_mysql_subpartition_clause(subpartition_by)
            sql = f"{sql}{sub_sql}"
            params.extend(sub_params)

        partitions = expr.partitions
        if partitions:
            partition_sql_parts = []
            for partition in partitions:
                partition_sql, partition_params = self.format_partition_definition_expression(partition)
                partition_sql_parts.append(partition_sql)
                params.extend(partition_params)
            sql = f"{sql} ({', '.join(partition_sql_parts)})"
        return sql, tuple(params)

    def format_mysql_partition_by_hash(self, expr: "MySQLPartitionByHash") -> Tuple[str, tuple]:
        """Format PARTITION BY HASH or LINEAR HASH."""
        if not self.supports_hash_table_partitioning():
            raise UnsupportedFeatureError(self.name, "HASH partitioning")
        linear = expr.method.upper() == "LINEAR HASH"
        if linear and not self.supports_linear_hash_partitioning():
            raise UnsupportedFeatureError(self.name, "LINEAR HASH partitioning")
        keyword = "LINEAR HASH" if linear else "HASH"

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)

        sql = f" PARTITION BY {keyword} ({', '.join(key_sql_parts)})"
        partitions_count = expr.partitions_count
        if partitions_count is not None:
            if not isinstance(partitions_count, int) or partitions_count <= 0:
                raise ValueError("partitions_count must be a positive integer")
            sql = f"{sql} PARTITIONS {partitions_count}"
        return sql, tuple(params)

    def format_mysql_partition_by_key(self, expr: "MySQLPartitionByKey") -> Tuple[str, tuple]:
        """Format PARTITION BY KEY or LINEAR KEY."""
        if not self.supports_key_table_partitioning():
            raise UnsupportedFeatureError(self.name, "KEY partitioning")
        linear = expr.method.upper() == "LINEAR KEY"
        if linear and not self.supports_linear_key_partitioning():
            raise UnsupportedFeatureError(self.name, "LINEAR KEY partitioning")
        keyword = "LINEAR KEY" if linear else "KEY"

        key_sql_parts = []
        params: List[Any] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_sql_parts.append(key_sql)
            params.extend(key_params)

        sql = f" PARTITION BY {keyword} ({', '.join(key_sql_parts)})"
        partitions_count = expr.partitions_count
        if partitions_count is not None:
            if not isinstance(partitions_count, int) or partitions_count <= 0:
                raise ValueError("partitions_count must be a positive integer")
            sql = f"{sql} PARTITIONS {partitions_count}"
        return sql, tuple(params)

    def format_partition_definition_expression(
        self, expr: "PartitionDefinitionExpression"
    ) -> Tuple[str, tuple]:
        """Format a MySQL partition definition."""
        params: List[Any] = []
        parts = ["PARTITION", self.format_identifier(expr.name)]
        partition_options = expr.options
        if partition_options is not None:
            if not self.supports_partition_definition_options():
                raise UnsupportedFeatureError(self.name, "partition definition options")

        if expr.less_than is not None:
            value_sql_parts = []
            for value in expr.less_than:
                value_sql, value_params = value.to_sql()
                value_sql_parts.append(value_sql)
                params.extend(value_params)
            parts.append(f"VALUES LESS THAN ({', '.join(value_sql_parts)})")
        elif expr.in_values is not None:
            value_sql_parts = []
            for value in expr.in_values:
                if isinstance(value, BaseExpression):
                    value_sql, value_params = value.to_sql()
                    value_sql_parts.append(value_sql)
                    params.extend(value_params)
                else:
                    inner_parts = []
                    for inner in value:
                        inner_sql, inner_params = inner.to_sql()
                        inner_parts.append(inner_sql)
                        params.extend(inner_params)
                    value_sql_parts.append(f"({', '.join(inner_parts)})")
            parts.append(f"VALUES IN ({', '.join(value_sql_parts)})")
        else:
            raise ValueError("Partition definition requires less_than or in_values.")
        if partition_options is not None:
            options_sql, options_params = self.format_partition_options_expression(
                partition_options
            )
            if options_sql:
                parts.append(options_sql)
            params.extend(options_params)
        subpartition_defs = expr.subpartitions
        if subpartition_defs:
            if not self.supports_subpartitioning():
                raise UnsupportedFeatureError(self.name, "subpartition definitions")
            sub_parts = []
            for sub_def in subpartition_defs:
                sub_sql, sub_params = self.format_subpartition_definition_expression(sub_def)
                sub_parts.append(sub_sql)
                params.extend(sub_params)
            parts.append(f"({', '.join(sub_parts)})")
        return " ".join(parts), tuple(params)

    def format_partition_options_expression(
        self, expr: Optional["PartitionOptionsExpression"]
    ) -> Tuple[str, tuple]:
        """Format MySQL partition definition options from an expression node."""
        from rhosocial.activerecord.backend.expression.statements import (
            PartitionOptionsExpression,
        )

        if not self.supports_partition_definition_options():
            raise UnsupportedFeatureError(self.name, "partition definition options")
        if expr is None:
            return "", ()
        if not isinstance(expr, PartitionOptionsExpression):
            raise TypeError(
                "partition options must be a PartitionOptionsExpression value, "
                f"got {type(expr).__name__}"
            )

        keyword_by_option = {
            "engine": "ENGINE",
            "comment": "COMMENT",
            "data_directory": "DATA DIRECTORY",
            "index_directory": "INDEX DIRECTORY",
            "max_rows": "MAX_ROWS",
            "min_rows": "MIN_ROWS",
            "tablespace": "TABLESPACE",
        }
        unknown = set(expr.options) - set(keyword_by_option)
        if unknown:
            raise ValueError(f"unsupported partition options: {', '.join(sorted(unknown))}")
        parts: List[str] = []
        for name, keyword in keyword_by_option.items():
            value = expr.options.get(name)
            if value is None:
                continue
            if name in {"engine", "tablespace"}:
                if not isinstance(value, str) or not value:
                    raise TypeError(f"{name} option must be a non-empty string")
                parts.append(f"{keyword} {self.format_identifier(value)}")
            elif name in {"comment", "data_directory", "index_directory"}:
                if not isinstance(value, str):
                    raise TypeError(f"{name} option must be a string")
                escaped = self.escape_sql_string(value)
                parts.append(f"{keyword} '{escaped}'")
            else:
                if not isinstance(value, int) or value < 0:
                    raise TypeError(f"{name} option must be a non-negative integer")
                parts.append(f"{keyword} {value}")
        return " ".join(parts), ()

    def format_mysql_get_partitions_expression(self, expr: "MySQLGetPartitionsExpression") -> Tuple[str, tuple]:
        """Format a ``SELECT ... FROM information_schema.PARTITIONS`` query.

        Args:
            expr: MySQLGetPartitionsExpression with the target table name.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        from rhosocial.activerecord.backend.expression import (
            Column,
            ComparisonPredicate,
            FunctionCall,
            Parameter,
            LogicalPredicate,
            OrderByClause,
            QueryStatement,
        )

        # MySQL's database is the catalog and there is no inner schema, so
        # ``information_schema`` is the outer slot. Putting it in ``schema_name``
        # would be refused rather than silently dropped.
        partitions = Table(expr.dialect, "PARTITIONS", catalog_name="information_schema")
        query = QueryStatement(
            expr.dialect,
            select=[
                Column(expr.dialect, "PARTITION_NAME", alias="name"),
                Column(expr.dialect, "PARTITION_METHOD", alias="method"),
                Column(expr.dialect, "PARTITION_EXPRESSION", alias="expression"),
                Column(expr.dialect, "PARTITION_DESCRIPTION", alias="description"),
                Column(expr.dialect, "TABLE_ROWS", alias="table_rows"),
                Column(expr.dialect, "DATA_LENGTH", alias="data_length"),
                Column(expr.dialect, "INDEX_LENGTH", alias="index_length"),
            ],
            from_=partitions,
            where=LogicalPredicate(
                expr.dialect,
                "AND",
                ComparisonPredicate(
                    expr.dialect,
                    "=",
                    Column(expr.dialect, "TABLE_SCHEMA"),
                    FunctionCall(expr.dialect, "DATABASE"),
                ),
                ComparisonPredicate(
                    expr.dialect,
                    "=",
                    Column(expr.dialect, "TABLE_NAME"),
                    Parameter(expr.dialect, expr.table_name),
                ),
                Column(expr.dialect, "PARTITION_NAME").is_not_null(),
            ),
            order_by=OrderByClause(expr.dialect, [(Column(expr.dialect, "PARTITION_NAME"), "ASC")]),
        )
        return query.to_sql()

    def format_mysql_partition_max_value(self, expr: "MySQLPartitionMaxValue") -> Tuple[str, tuple]:
        """Format the ``MAXVALUE`` partition boundary token.

        Its own entry, not a branch of the value entry: ``MAXVALUE`` is a
        token the boundary grammar names, while a value is a scalar the
        entry below converts by type. One function branching on the node's
        class is the "one entry, several contracts" shape the architecture
        rules refuse.
        """
        if not self.supports_partition_value_maxvalue():
            raise UnsupportedFeatureError(self.name, "MAXVALUE partition boundary")
        return "MAXVALUE", ()

    def format_mysql_partition_value(self, expr: "MySQLPartitionValue") -> Tuple[str, tuple]:
        """Format a MySQL partition boundary value."""
        from datetime import date, datetime
        from decimal import Decimal
        from math import isfinite

        value = expr.value
        if value is None:
            return "NULL", ()
        if isinstance(value, bool):
            raise TypeError("partition value must not be bool")
        if isinstance(value, int):
            return str(value), ()
        if isinstance(value, float):
            if not isfinite(value):
                raise ValueError("partition value float must be finite")
            return repr(value), ()
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError("partition value Decimal must be finite")
            return str(value), ()
        if isinstance(value, datetime):
            escaped = self.escape_sql_string(value.isoformat(sep=" "))
            return f"'{escaped}'", ()
        if isinstance(value, date):
            escaped = self.escape_sql_string(value.isoformat())
            return f"'{escaped}'", ()
        if isinstance(value, str):
            escaped = self.escape_sql_string(value)
            return f"'{escaped}'", ()
        raise TypeError(
            "partition value must be str, int, float, Decimal, "
            f"date, datetime, or None, got {type(value).__name__}"
        )

    def format_mysql_subpartition_clause(self, expr: "MySQLSubpartitionClause") -> Tuple[str, tuple]:
        """Format ``SUBPARTITION BY {HASH|KEY}(...) SUBPARTITIONS N``.

        Args:
            expr: MySQLSubpartitionClause with strategy, optional expression,
                  optional count, and optional explicit definitions.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: if subpartitioning is not supported.
            TypeError: if strategy is not a supported subpartition strategy.
        """
        # All declared keys are rendered as one column list: MySQL spells
        # ``SUBPARTITION BY HASH (a, b)`` exactly like ``PARTITION BY KEY (a, b)``.
        if not self.supports_subpartitioning():
            raise UnsupportedFeatureError(self.name, "subpartitioning")

        strategy = expr.strategy.value
        if strategy not in ("HASH", "LINEAR HASH", "KEY", "LINEAR KEY"):
            raise TypeError(f"Unsupported subpartition strategy: {strategy}")

        params: List[Any] = []
        key_parts: List[str] = []
        for key in expr.keys:
            key_sql, key_params = key.to_sql()
            key_parts.append(key_sql)
            params.extend(key_params)
        key_str = f" ({', '.join(key_parts)})" if key_parts else ""

        sql = f" SUBPARTITION BY {strategy}{key_str}"
        if expr.count is not None:
            sql = f"{sql} SUBPARTITIONS {expr.count}"
        return sql, tuple(params)

    def format_subpartition_definition_expression(
        self, expr: "SubpartitionDefinitionExpression"
    ) -> Tuple[str, tuple]:
        """Format a single ``SUBPARTITION name ...`` clause.

        Args:
            expr: a subpartition definition expression carrying a name
                  and, optionally, partition options.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            ValueError: if the definition name is empty.
        """
        if not expr.name or not expr.name.strip():
            raise ValueError("subpartition name must not be empty")
        parts = ["SUBPARTITION", self.format_identifier(expr.name)]
        params: List[Any] = []
        partition_options = getattr(expr, "options", None)
        if partition_options is not None:
            options_sql, options_params = self.format_partition_options_expression(
                partition_options
            )
            if options_sql:
                parts.append(options_sql)
            params.extend(options_params)
        return " ".join(parts), tuple(params)

    def format_mysql_add_partition_expression(self, expr: "MySQLAddPartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... ADD PARTITION.

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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
        partitions = getattr(
            expr,
            "partitions",
            [expr.partition] if isinstance(expr.partition, str) else list(expr.partition),
        )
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

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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
            # The server's default is WITHOUT VALIDATION; an unset pair renders
            # nothing rather than picking a spelling the caller did not ask for.
            validation = ""
        sql = (
            f"ALTER TABLE {table_sql} EXCHANGE PARTITION "
            f"{self.format_identifier(expr.partition)} WITH TABLE {exchange_table_sql}{validation}"
        )
        return sql, tuple(table_params) + tuple(exchange_table_params)

    def render_partition_name_list(self, expr: Sequence[str]) -> str:
        """Format a non-empty partition name list."""
        if not expr:
            raise ValueError("partitions must not be empty")
        return ", ".join(self.format_identifier(partition) for partition in expr)

    def format_mysql_remove_partitioning_expression(
        self,
        expr: "MySQLRemovePartitioningExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REMOVE PARTITIONING.

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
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

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_analyze_partition():
            raise UnsupportedFeatureError(self.name, "ANALYZE PARTITION")
        require_kind(expr.table, Table, "MySQLAnalyzePartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = self.render_partition_name_list(expr.partitions)
        return f"ALTER TABLE {table_sql} ANALYZE PARTITION {partitions}", tuple(table_params)

    def format_mysql_check_partition_expression(
        self,
        expr: "MySQLCheckPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... CHECK PARTITION.

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_check_partition():
            raise UnsupportedFeatureError(self.name, "CHECK PARTITION")
        require_kind(expr.table, Table, "MySQLCheckPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = self.render_partition_name_list(expr.partitions)
        return f"ALTER TABLE {table_sql} CHECK PARTITION {partitions}", tuple(table_params)

    def format_mysql_optimize_partition_expression(
        self,
        expr: "MySQLOptimizePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... OPTIMIZE PARTITION.

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_optimize_partition():
            raise UnsupportedFeatureError(self.name, "OPTIMIZE PARTITION")
        require_kind(expr.table, Table, "MySQLOptimizePartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = self.render_partition_name_list(expr.partitions)
        return f"ALTER TABLE {table_sql} OPTIMIZE PARTITION {partitions}", tuple(table_params)

    def format_mysql_rebuild_partition_expression(
        self,
        expr: "MySQLRebuildPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REBUILD PARTITION.

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_rebuild_partition():
            raise UnsupportedFeatureError(self.name, "REBUILD PARTITION")
        require_kind(expr.table, Table, "MySQLRebuildPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = self.render_partition_name_list(expr.partitions)
        return f"ALTER TABLE {table_sql} REBUILD PARTITION {partitions}", tuple(table_params)

    def format_mysql_repair_partition_expression(
        self,
        expr: "MySQLRepairPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REPAIR PARTITION.

        Each object is checked before it is rendered because a partition
        statement names its table and only its table: a View or a Sequence in
        that slot renders through its own formatter and produces a
        well-formed ALTER TABLE against the wrong kind of object.

        Raises:
            ``expr.table`` is not a Table.
        """
        if not self.supports_repair_partition():
            raise UnsupportedFeatureError(self.name, "REPAIR PARTITION")
        require_kind(expr.table, Table, "MySQLRepairPartitionExpression.table")
        table_sql, table_params = expr.table.to_sql()
        partitions = self.render_partition_name_list(expr.partitions)
        return f"ALTER TABLE {table_sql} REPAIR PARTITION {partitions}", tuple(table_params)

    # ------------------------------------------------------------------
    # Partition lifecycle helpers (composing low-level DDL expressions)
    # ------------------------------------------------------------------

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
