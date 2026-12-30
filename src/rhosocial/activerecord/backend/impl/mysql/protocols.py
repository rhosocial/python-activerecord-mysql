# src/rhosocial/activerecord/backend/impl/mysql/protocols.py
"""MySQL dialect-specific protocol definitions.

This module defines protocols for features exclusive to MySQL,
which are not part of the SQL standard and not supported by other
mainstream databases.

Note: MySQL-specific protocols extend generic protocols to avoid interface overlap.
When a MySQL protocol extends a generic protocol, dialects only need to implement
the MySQL-specific protocol - isinstance checks for the generic protocol will still work.
"""

from typing import Protocol, runtime_checkable, Tuple, Any, FrozenSet, Optional, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.protocols import PartitionMaintenanceSupport

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.query_parts.query_parts import (
        ForUpdateClause,
    )
    from rhosocial.activerecord.backend.expression.statements.ddl_table import (
        ColumnDefinition,
        CreateTableStatement,
        IndexDefinition,
        StorageOptionsExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.functions.json import (
        MySQLJSONArrayExpression,
        MySQLJSONContainsExpression,
        MySQLJSONExtractExpression,
        MySQLJSONObjectExpression,
        MySQLJSONRemoveExpression,
        MySQLJSONSearchExpression,
        MySQLJSONSetExpression,
        MySQLJSONTypeExpression,
        MySQLJSONUnquoteExpression,
        MySQLJSONValidExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.functions.set_type import (
        MySQLFindInSetExpression,
        MySQLSetContainsExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.functions.spatial import (
        MySQLCreateSpatialIndexStatement,
        MySQLSTAsGeoJSONExpression,
        MySQLSTAsTextExpression,
        MySQLSTContainsExpression,
        MySQLSTDistanceExpression,
        MySQLSTGeomFromTextExpression,
        MySQLSTGeomFromWKBExpression,
        MySQLSTWithinExpression,
        MySQLSpatialLiteralExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against import (
        MySQLMatchAgainstExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (
        MySQLJSONTableExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements.fulltext import (
        MySQLFulltextIndexOptionsExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements.json_duality_view import (
        MySQLDualityObjectBodyExpression,
        MySQLDualityObjectSelectExpression,
        MySQLNestedDualityExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements.maintenance import (
        MySQLAnalyzeTableStatement,
        MySQLCheckTableStatement,
        MySQLChecksumTableStatement,
        MySQLOptimizeTableStatement,
        MySQLRepairTableStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements.partition_lifecycle import (
        MySQLAddPartitionHelper,
        MySQLAddSubpartitionHelper,
        MySQLCoalescePartitionHelper,
        MySQLDropOldestPartitionHelper,
        MySQLReorganizePartitionHelper,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements.table_expr import (
        MySQLStorageOptionsExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements.vector import (
        MySQLCreateVectorIndexStatement,
        MySQLDistanceCosineExpression,
        MySQLDistanceDotExpression,
        MySQLDistanceEuclideanExpression,
        MySQLStringToVectorExpression,
        MySQLVectorDimExpression,
        MySQLVectorExpression,
        MySQLVectorToStringExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.value_types.set_type import (
        MySQLSetLiteralExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLAlterTableStatement,
    )
    from rhosocial.activerecord.backend.expression.statements import (
        OnConflictClause,
        PartitionDefinitionExpression,
        PartitionOptionsExpression,
        SubpartitionDefinitionExpression,
    )
    from rhosocial.activerecord.backend.expression.value_types.proposed import (
        ProposedValue,
    )
    from rhosocial.activerecord.backend.expression.statements import (
        ChangeColumnAction,
        ModifyColumnAction,
    )
    from rhosocial.activerecord.backend.expression.statements import (
        CreateTableLikeStatement,
        TableCheckConstraint,
        TableForeignKeyConstraint,
    )
    from rhosocial.activerecord.backend.expression.statements import (
        CreateTriggerStatement,
        DropTriggerStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLCacheIndexStatement,
        MySQLCloneStatement,
        MySQLCreateUserStatement,
        MySQLDoStatement,
        MySQLDropUserStatement,
        MySQLFlushStatement,
        MySQLGrantStatement,
        MySQLHelpStatement,
        MySQLHandlerCloseStatement,
        MySQLHandlerOpenStatement,
        MySQLHandlerReadStatement,
        MySQLInstallComponentStatement,
        MySQLInstallPluginStatement,
        MySQLKillStatement,
        MySQLLoadIndexIntoCacheStatement,
        MySQLResetStatement,
        MySQLRestartStatement,
        MySQLRevokeStatement,
        MySQLShutdownStatement,
        MySQLBinlogStatement,
        MySQLUninstallComponentStatement,
        MySQLUninstallPluginStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLCreateJsonDualityViewStatement,
        MySQLDropJsonDualityViewStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLLoadDataOptions,
        MySQLLoadDataStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLLoadXMLStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
        MySQLOptimizerHintExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.sources import (
        MySQLIndexHintedRelationRef,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.query_parts import (
        MySQLAddPartitionExpression,
        MySQLAnalyzePartitionExpression,
        MySQLCheckPartitionExpression,
        MySQLCoalescePartitionExpression,
        MySQLDropPartitionExpression,
        MySQLExchangePartitionExpression,
        MySQLGetPartitionsExpression,
        MySQLOptimizePartitionExpression,
        MySQLPartitionByHash,
        MySQLPartitionByKey,
        MySQLPartitionByList,
        MySQLPartitionByListColumns,
        MySQLPartitionByRange,
        MySQLPartitionByRangeColumns,
        MySQLPartitionMaxValue,
        MySQLPartitionValue,
        MySQLRebuildPartitionExpression,
        MySQLReorganizePartitionExpression,
        MySQLRemovePartitioningExpression,
        MySQLRepairPartitionExpression,
        MySQLSubpartitionClause,
        MySQLTruncatePartitionExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLRenameTableStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLCallStatement,
        MySQLCreateFunctionStatement,
        MySQLCreateProcedureStatement,
        MySQLDropFunctionStatement,
        MySQLDropProcedureStatement,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLInlineIndexExpression,
    )
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLTableStatement,
        MySQLValuesExpression,
    )

from rhosocial.activerecord.backend.dialect.protocols import (
    IndexObjectSupport,
    JSONSupport,
    LockingSupport,
    PartitionSupport,
    TableObjectSupport,
)


@runtime_checkable
class MySQLDMLOperationSupport(Protocol):
    """MySQL-specific DML operations protocol.

    Feature Source: MySQL native (not SQL standard)

    MySQL DML features beyond SQL standard:
    - INSERT IGNORE: Silently ignore rows that would cause duplicate key errors
    - REPLACE INTO: Delete and re-insert on duplicate key (changes AUTO_INCREMENT)
    - LOAD DATA INFILE: High-performance bulk data import

    Official Documentation:
    - INSERT: https://dev.mysql.com/doc/refman/8.0/en/insert.html
    - REPLACE: https://dev.mysql.com/doc/refman/8.0/en/replace.html
    - LOAD DATA: https://dev.mysql.com/doc/refman/8.0/en/load-data.html

    Version Requirements:
    - INSERT IGNORE: All MySQL versions
    - REPLACE INTO: All MySQL versions
    - LOAD DATA INFILE: All MySQL versions

    Usage:
        INSERT IGNORE is carried as a typed field on the backend's
        ``MySQLInsertExpression``:
        ```python
        MySQLInsertExpression(
            dialect,
            into=Table(dialect, 'users'),
            source=ValuesSource(...),
            ignore=True,  # Generates INSERT IGNORE
        )
        ```
    """

    def supports_insert_ignore(self) -> bool:
        """Whether INSERT IGNORE is supported.

        MySQL supports INSERT IGNORE to silently ignore rows that would
        cause duplicate key errors instead of raising an error.
        """
        ...

    def supports_replace_into(self) -> bool:
        """Whether REPLACE INTO is supported.

        MySQL supports REPLACE INTO which deletes and re-inserts on
        duplicate key. Note: AUTO_INCREMENT value changes on replacement.
        """
        ...

    def supports_load_data(self) -> bool:
        """Whether LOAD DATA INFILE is supported.

        MySQL supports LOAD DATA INFILE for high-performance bulk data
        import from files. LOCAL variant reads files from the client.
        """
        ...

    def format_mysql_load_data_statement(self, expr: "MySQLLoadDataStatement") -> Tuple[str, tuple]:
        """Format LOAD DATA INFILE statement.

        Args:
            expr: MySQLLoadDataStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_load_data_options(self, expr: "MySQLLoadDataOptions") -> Tuple[str, tuple]:
        """Format the LOAD DATA clauses that follow ``INTO TABLE``.

        Args:
            expr: MySQLLoadDataOptions instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_on_conflict_clause(self, expr: "OnConflictClause") -> Tuple[str, tuple]:
        """Format ON DUPLICATE KEY UPDATE clause (MySQL upsert).

        MySQL uses ON DUPLICATE KEY UPDATE instead of the SQL-standard
        ON CONFLICT clause for upsert operations.

        Args:
            expr: OnConflictClause or equivalent instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_proposed_value(self, expr: "ProposedValue") -> Tuple[str, tuple]:
        """Spell the value the INSERT proposes for a column as ``VALUES(col)``."""
        ...


@runtime_checkable
class MySQLTriggerSupport(Protocol):
    """MySQL trigger DDL protocol.

    Feature Source: Native support (no extension required)

    MySQL triggers:
    - BEFORE/AFTER: Timing
    - INSERT/UPDATE/DELETE: Event
    - FOR EACH ROW: Level (only row-level triggers supported)
    - NEW/OLD: Row references

    Official Documentation:
    - CREATE TRIGGER: https://dev.mysql.com/doc/refman/8.0/en/create-trigger.html
    - DROP TRIGGER: https://dev.mysql.com/doc/refman/8.0/en/drop-trigger.html

    Version Requirements:
    - Triggers: MySQL 5.0.2+
    - CREATE TRIGGER IF NOT EXISTS: MySQL 8.0.29+
    - DROP TRIGGER IF EXISTS: MySQL 5.0.32+
    """

    def supports_trigger(self) -> bool:
        """Whether triggers are supported."""
        ...

    def supports_create_trigger(self) -> bool:
        """Whether CREATE TRIGGER is supported."""
        ...

    def supports_drop_trigger(self) -> bool:
        """Whether DROP TRIGGER is supported."""
        ...

    def supports_trigger_if_not_exists(self) -> bool:
        """Whether CREATE TRIGGER IF NOT EXISTS is supported (MySQL 8.0.29+)."""
        ...

    def supports_trigger_if_exists(self) -> bool:
        """Whether DROP TRIGGER IF EXISTS is supported (MySQL 5.0.32+)."""
        ...

    def supports_instead_of_trigger(self) -> bool:
        """Whether INSTEAD OF triggers are supported.

        MySQL does NOT support INSTEAD OF triggers (only BEFORE/AFTER).
        This method always returns False for MySQL.
        """
        ...

    def supports_statement_trigger(self) -> bool:
        """Whether statement-level triggers are supported.

        MySQL only supports row-level triggers (FOR EACH ROW).
        This method always returns False for MySQL.
        """
        ...

    def supports_trigger_referencing(self) -> bool:
        """Whether trigger referencing (NEW/OLD) is supported.

        MySQL supports NEW and OLD row references in triggers.
        """
        ...

    def supports_trigger_when(self) -> bool:
        """Whether WHEN condition on triggers is supported.

        MySQL does NOT support WHEN condition on triggers.
        This method always returns False for MySQL.
        """
        ...

    def format_create_trigger_statement(self, expr: "CreateTriggerStatement") -> Tuple[str, tuple]:
        """Format CREATE TRIGGER statement.

        Args:
            expr: CreateTriggerStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_drop_trigger_statement(self, expr: "DropTriggerStatement") -> Tuple[str, tuple]:
        """Format DROP TRIGGER statement.

        Args:
            expr: DropTriggerStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLTableSupport(TableObjectSupport, Protocol):
    """MySQL table DDL protocol.

    Feature Source: Native support (no extension required)

    MySQL table features beyond SQL standard:
    - ENGINE storage engine selection
    - CHARSET/COLLATE character set options
    - AUTO_INCREMENT column attribute
    - Inline index definitions in CREATE TABLE
    - Table-level COMMENT
    - CREATE TABLE ... LIKE syntax
    - Row format options

    Official Documentation:
    - CREATE TABLE: https://dev.mysql.com/doc/refman/8.0/en/create-table.html
    - CREATE TABLE ... LIKE: https://dev.mysql.com/doc/refman/8.0/en/create-table-like.html

    Version Requirements:
    - Basic features: All versions
    - Various storage engines: MySQL 5.5+
    """

    def supports_create_table_as_bind_parameters(self) -> bool:
        """Whether this statement's body may carry bind parameters.

        Defaults to ``False``: a DDL statement carries no bind parameters
        unless the dialect says it can, so a dialect that does not answer
        refuses rather than emitting a statement the engine may reject. A
        dialect whose engine accepts them returns ``True``.
        """
        ...  # pragma: no cover

    def supports_create_table_like(self) -> bool:
        """Whether CREATE TABLE ... LIKE is supported.

        MySQL supports copying table structure with LIKE syntax.
        """
        ...

    def supports_if_not_exists_table(self) -> bool:
        """Whether CREATE TABLE IF NOT EXISTS is supported."""
        ...

    def supports_if_exists_table(self) -> bool:
        """Whether DROP TABLE IF EXISTS is supported."""
        ...

    def supports_inline_index(self) -> bool:
        """Whether index definitions may be inlined in CREATE TABLE."""
        ...

    def supports_table_comment(self) -> bool:
        """Whether an inline table-level ``COMMENT 'text'`` is supported."""
        ...

    def supports_storage_engine_option(self) -> bool:
        """Whether ENGINE option is supported.

        MySQL supports multiple storage engines (InnoDB, MyISAM, etc.).
        """
        ...

    def supports_charset_option(self) -> bool:
        """Whether CHARSET/COLLATE options are supported.

        MySQL supports character set and collation at table level.
        """
        ...

    def format_create_table_statement(self, expr: "CreateTableStatement") -> Tuple[str, tuple]:
        """Format CREATE TABLE statement."""
        ...

    def format_create_table_like_statement(
        self, expr: "CreateTableLikeStatement"
    ) -> Tuple[str, tuple]:
        """Format CREATE TABLE ... LIKE statement."""
        ...

    def format_column_definition(self, expr: "ColumnDefinition") -> Tuple[str, tuple]:
        """Format a column definition with MySQL-specific syntax (AUTO_INCREMENT, etc.)."""
        ...

    def supports_column_comment(self) -> bool:
        """Whether an inline column COMMENT is supported (MySQL: yes)."""
        ...

    def format_table_check_constraint(
        self, expr: "TableCheckConstraint"
    ) -> Tuple[str, tuple]:
        """Format the table-level ``CHECK`` body, refusing it below 8.0.16."""
        ...

    def format_table_foreign_key_constraint(
        self, expr: "TableForeignKeyConstraint"
    ) -> Tuple[str, tuple]:
        """Format the table-level ``FOREIGN KEY`` with MySQL's spaced column list."""
        ...

    def format_index_definition(self, expr: "IndexDefinition") -> Tuple[str, tuple]:
        """Format an inline INDEX definition inside CREATE TABLE."""
        ...

    def format_mysql_inline_index_expression(
        self, expr: "MySQLInlineIndexExpression"
    ) -> Tuple[str, tuple]:
        """Format a MySQLInlineIndexExpression from its declared index."""
        ...

    def format_storage_options_expression(self, expr: "StorageOptionsExpression") -> Tuple[str, tuple]:
        """Format MySQL table storage options (ENGINE, CHARSET, etc.)."""
        ...

    def format_mysql_storage_options_expression(self, expr: "MySQLStorageOptionsExpression") -> Tuple[str, tuple]:
        """Format the MySQL storage-options node."""
        ...


@runtime_checkable
class MySQLPartitionSupport(PartitionSupport, Protocol):
    __capability_group__ = "partition"

    """MySQL table partitioning protocol.

    MySQL extends the generic PartitionSupport contract with MySQL-specific
    partitioning strategies and ALTER TABLE partition maintenance statements.
    Executable maintenance statements are represented by MySQL-specific
    expressions and formatted by the methods declared here.
    """

    def supports_range_columns_partitioning(self) -> bool:
        """Whether RANGE COLUMNS partitioning is supported."""
        ...

    def supports_list_columns_partitioning(self) -> bool:
        """Whether LIST COLUMNS partitioning is supported."""
        ...

    def supports_key_table_partitioning(self) -> bool:
        """Whether KEY partitioning is supported."""
        ...

    def supports_linear_hash_partitioning(self) -> bool:
        """Whether LINEAR HASH partitioning is supported."""
        ...

    def supports_linear_key_partitioning(self) -> bool:
        """Whether LINEAR KEY partitioning is supported."""
        ...

    def supports_partition_definition_options(self) -> bool:
        """Whether partition definitions support extra MySQL options."""
        ...

    def supports_partition_value_maxvalue(self) -> bool:
        """Whether MAXVALUE partition boundary token is supported."""
        ...

















    def format_partition_definition_expression(
        self, expr: "PartitionDefinitionExpression"
    ) -> Tuple[str, tuple]:
        """Format a MySQL PARTITION definition."""
        ...

    def format_partition_options_expression(
        self, expr: "PartitionOptionsExpression"
    ) -> Tuple[str, tuple]:
        """Format MySQL PARTITION definition options."""
        ...

    def format_mysql_get_partitions_expression(self, expr: "MySQLGetPartitionsExpression") -> Tuple[str, tuple]:
        """Format a ``SELECT ... FROM information_schema.PARTITIONS`` query.

        Args:
            expr: MySQLGetPartitionsExpression with the target table name.

        Returns:
            Tuple of (SQL string, parameters tuple).
        """
        ...

    def format_mysql_partition_max_value(self, expr: "MySQLPartitionMaxValue") -> Tuple[str, tuple]:
        """Format the ``MAXVALUE`` partition boundary token."""
        ...

    def format_mysql_partition_value(self, expr: "MySQLPartitionValue") -> Tuple[str, tuple]:
        """Format a MySQL partition boundary value."""
        ...

    def format_mysql_subpartition_clause(self, expr: "MySQLSubpartitionClause") -> Tuple[str, tuple]:
        """Format ``SUBPARTITION BY {HASH|KEY}(...) SUBPARTITIONS N``.

        Args:
            expr: MySQLSubpartitionClause with strategy, optional expression,
                  optional count, and optional explicit definitions.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            UnsupportedFeatureError: if subpartitioning is not supported.
        """
        ...

    def format_subpartition_definition_expression(
        self, expr: "SubpartitionDefinitionExpression"
    ) -> Tuple[str, tuple]:
        """Format a single ``SUBPARTITION name ...`` clause.

        Args:
            expr: a subpartition definition expression carrying a name
                  and optional partition options.

        Returns:
            Tuple of (SQL string, parameters tuple).

        Raises:
            ValueError: if the definition name is empty.
        """
        ...

    def format_mysql_partition_by_range(self, expr: "MySQLPartitionByRange") -> Tuple[str, tuple]:
        """Format PARTITION BY RANGE."""
        ...

    def format_mysql_partition_by_range_columns(self, expr: "MySQLPartitionByRangeColumns") -> Tuple[str, tuple]:
        """Format PARTITION BY RANGE COLUMNS."""
        ...

    def format_mysql_partition_by_list(self, expr: "MySQLPartitionByList") -> Tuple[str, tuple]:
        """Format PARTITION BY LIST."""
        ...

    def format_mysql_partition_by_list_columns(self, expr: "MySQLPartitionByListColumns") -> Tuple[str, tuple]:
        """Format PARTITION BY LIST COLUMNS."""
        ...

    def format_mysql_partition_by_hash(self, expr: "MySQLPartitionByHash") -> Tuple[str, tuple]:
        """Format PARTITION BY HASH or LINEAR HASH."""
        ...

    def format_mysql_partition_by_key(self, expr: "MySQLPartitionByKey") -> Tuple[str, tuple]:
        """Format PARTITION BY KEY or LINEAR KEY."""
        ...


















@runtime_checkable
class MySQLPartitionMaintenanceSupport(PartitionMaintenanceSupport, Protocol):
    """MySQL-specific members of the partition-maintenance group."""

    __capability_group__ = "partition_maintenance"

    def supports_reorganize_partition(self) -> bool:
        """Whether MySQL's REORGANIZE PARTITION mechanism is available."""
        ...

    def format_mysql_add_partition_expression(self, expr: "MySQLAddPartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... ADD PARTITION."""
        ...

    def format_mysql_drop_partition_expression(self, expr: "MySQLDropPartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... DROP PARTITION."""
        ...

    def format_mysql_truncate_partition_expression(self, expr: "MySQLTruncatePartitionExpression") -> Tuple[str, tuple]:
        """Format ALTER TABLE ... TRUNCATE PARTITION."""
        ...

    def format_mysql_reorganize_partition_expression(
        self,
        expr: "MySQLReorganizePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REORGANIZE PARTITION."""
        ...

    def format_mysql_exchange_partition_expression(
        self,
        expr: "MySQLExchangePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... EXCHANGE PARTITION."""
        ...

    def format_mysql_remove_partitioning_expression(
        self,
        expr: "MySQLRemovePartitioningExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REMOVE PARTITIONING."""
        ...

    def format_mysql_coalesce_partition_expression(
        self,
        expr: "MySQLCoalescePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... COALESCE PARTITION."""
        ...

    def format_mysql_add_partition_helper(self, expr: "MySQLAddPartitionHelper") -> Tuple[str, tuple]:
        """Format a MySQLAddPartitionHelper (generated partition names)."""
        ...

    def format_mysql_coalesce_partition_helper(self, expr: "MySQLCoalescePartitionHelper") -> Tuple[str, tuple]:
        """Format a MySQLCoalescePartitionHelper (with count validation)."""
        ...

    def format_mysql_drop_oldest_partition_helper(self, expr: "MySQLDropOldestPartitionHelper") -> Tuple[str, tuple]:
        """Format a MySQLDropOldestPartitionHelper (lexicographically oldest)."""
        ...

    def format_mysql_reorganize_partition_helper(self, expr: "MySQLReorganizePartitionHelper") -> Tuple[str, tuple]:
        """Format a MySQLReorganizePartitionHelper."""
        ...

    def format_mysql_add_subpartition_helper(self, expr: "MySQLAddSubpartitionHelper") -> Tuple[str, tuple]:
        """Format a MySQLAddSubpartitionHelper (partition + subpartitions)."""
        ...

    def format_mysql_analyze_partition_expression(
        self,
        expr: "MySQLAnalyzePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... ANALYZE PARTITION."""
        ...

    def format_mysql_check_partition_expression(
        self,
        expr: "MySQLCheckPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... CHECK PARTITION."""
        ...

    def format_mysql_optimize_partition_expression(
        self,
        expr: "MySQLOptimizePartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... OPTIMIZE PARTITION."""
        ...

    def format_mysql_rebuild_partition_expression(
        self,
        expr: "MySQLRebuildPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REBUILD PARTITION."""
        ...

    def format_mysql_repair_partition_expression(
        self,
        expr: "MySQLRepairPartitionExpression",
    ) -> Tuple[str, tuple]:
        """Format ALTER TABLE ... REPAIR PARTITION."""
        ...


@runtime_checkable
class MySQLSetTypeSupport(Protocol):
    """MySQL SET type protocol.

    Feature Source: MySQL native (not SQL standard)

    MySQL SET features:
    - String object with zero or more values from predefined list
    - Stored as integer (bit flags) internally
    - Maximum 64 members
    - Supports FIND_IN_SET, LIKE operations
    - Automatically sorted on storage

    Official Documentation:
    - SET Type: https://dev.mysql.com/doc/refman/8.0/en/set.html

    Version Requirements:
    - All MySQL versions
    """

    def supports_set_type(self) -> bool:
        """Whether SET type is supported."""
        ...

    def format_mysql_set_literal_expression(self, expr: "MySQLSetLiteralExpression") -> Tuple[str, tuple]:
        """Format a MySQLSetLiteralExpression node.

        Args:
            expr: MySQLSetLiteralExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_find_in_set_expression(self, expr: "MySQLFindInSetExpression") -> Tuple[str, tuple]:
        """Format a MySQLFindInSetExpression node.

        Args:
            expr: MySQLFindInSetExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_set_contains_expression(self, expr: "MySQLSetContainsExpression") -> Tuple[str, tuple]:
        """Format a MySQLSetContainsExpression node.

        Args:
            expr: MySQLSetContainsExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLTypeSupport(Protocol):
    """MySQL's own ``DataType`` families, stated as a contract.

    Feature Source: MySQL native (not SQL standard)

    A ``DataType`` declares its concept in a ``name`` and the dialect renders it
    through ``format_data_type_<name>`` — a naming convention, so the shape of a
    type family is *implied* rather than declared. This protocol is where the
    families MySQL owns say so out loud: for each of its exclusive types there
    is both a support switch and a formatting entry point here, so a family has
    one stated shape instead of existing only as a naming pattern, and drift
    between the declaration and the mixin is catchable by a test.

    The families it covers are the ones no other MySQL protocol does:

    * **integer widths with ``UNSIGNED`` / ``ZEROFILL``** — ``mysql_tinyint``,
      ``mysql_smallint``, ``mysql_mediumint``, ``mysql_int``, ``mysql_bigint``.
      ``UNSIGNED`` is a *field* on the core integer classes (it changes the
      representable range), and ``ZEROFILL`` is a MySQL-only display attribute;
      both ride on the ``mysql_``-namespaced type so a schema diff can see them.
      Five widths, not four: ``MEDIUMINT`` is 3 bytes and has no core concept of
      that width, so it is a class of its own rather than a spelling.
    * **integer cast targets** — ``mysql_signed`` and ``mysql_unsigned``. These
      are the two names ``CAST(x AS ...)`` accepts and the server rejects each
      for the other. They are *not* unsigned column types; unsigned columns are
      the five types above carrying ``unsigned=True``.
    * **BLOB size variants** — ``TINYBLOB`` / ``BLOB`` / ``MEDIUMBLOB`` /
      ``LONGBLOB``, which differ only in maximum length.
    * **TEXT size variants** — ``TINYTEXT`` / ``TEXT`` / ``MEDIUMTEXT`` /
      ``LONGTEXT``, likewise.
    * **the remaining MySQL-only types** — ``mysql_bit`` (``BIT(n)``, a bit
      string), ``mysql_year`` (``YEAR``, a one-byte year), ``mysql_binary`` /
      ``mysql_varbinary`` (the byte-string types the framework reaches MySQL
      through), ``mysql_uuid`` (MySQL has no UUID type, so a UUID is the 16 raw
      bytes of a ``BINARY(16)`` column — a class of its own because the width
      is fixed by the concept and cannot be left to the caller), and
      ``mysql_enum`` (``ENUM`` plus the charset/collation attributes).

    Three families are declared elsewhere and deliberately not repeated here:
    ``SET`` in :class:`MySQLSetTypeSupport`, the spatial types in
    :class:`MySQLSpatialSupport`, and ``VECTOR`` in :class:`MySQLVectorSupport`.

    Official Documentation:
    - Integer types: https://dev.mysql.com/doc/refman/8.0/en/integer-types.html
    - String types: https://dev.mysql.com/doc/refman/8.0/en/string-types.html
    - Bit and Year: https://dev.mysql.com/doc/refman/8.0/en/bit.html
    - ENUM/SET: https://dev.mysql.com/doc/refman/8.0/en/enum.html

    Version Requirements:
    - All of the above: every MySQL version, except ``VECTOR`` (see
      :class:`MySQLVectorSupport`) and ``JSON`` (see
      :class:`MySQLJSONFunctionSupport`).
    """

    # ``suggest_substitute_types`` is declared by core's
    # ``DataTypeSuggestionSupport`` and is deliberately not repeated here: it is
    # not a MySQL-exclusive family, and duplicating the stub would let the two
    # declarations drift apart. This protocol states only the families MySQL owns.

    # --- integer widths with UNSIGNED / ZEROFILL ---

    def supports_data_type_mysql_tinyint(self) -> bool:
        """Whether the ``mysql_tinyint`` type is supported."""
        ...

    def format_data_type_mysql_tinyint(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``TINYINT`` with its ``UNSIGNED`` / ``ZEROFILL`` attributes."""
        ...

    def supports_data_type_mysql_smallint(self) -> bool:
        """Whether the ``mysql_smallint`` type is supported."""
        ...

    def format_data_type_mysql_smallint(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``SMALLINT`` with its ``UNSIGNED`` / ``ZEROFILL`` attributes."""
        ...

    def supports_data_type_mysql_mediumint(self) -> bool:
        """Whether the ``mysql_mediumint`` type is supported."""
        ...

    def format_data_type_mysql_mediumint(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``MEDIUMINT`` with its ``UNSIGNED`` / ``ZEROFILL`` attributes."""
        ...

    def supports_data_type_mysql_int(self) -> bool:
        """Whether the ``mysql_int`` type is supported."""
        ...

    def format_data_type_mysql_int(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``INT`` with its ``UNSIGNED`` / ``ZEROFILL`` attributes."""
        ...

    def supports_data_type_mysql_bigint(self) -> bool:
        """Whether the ``mysql_bigint`` type is supported."""
        ...

    def format_data_type_mysql_bigint(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``BIGINT`` with its ``UNSIGNED`` / ``ZEROFILL`` attributes."""
        ...

    # --- integer cast targets (SIGNED / UNSIGNED) ---

    def supports_data_type_mysql_signed(self) -> bool:
        """Whether ``CAST(x AS SIGNED)`` is supported."""
        ...

    def format_data_type_mysql_signed(self, expr: Any) -> Tuple[str, tuple]:
        """Render the ``SIGNED`` cast target."""
        ...

    def supports_data_type_mysql_unsigned(self) -> bool:
        """Whether ``CAST(x AS UNSIGNED)`` is supported."""
        ...

    def format_data_type_mysql_unsigned(self, expr: Any) -> Tuple[str, tuple]:
        """Render the ``UNSIGNED`` cast target."""
        ...

    # --- BLOB size variants ---

    def supports_data_type_mysql_tinyblob(self) -> bool:
        """Whether ``TINYBLOB`` is supported."""
        ...

    def format_data_type_mysql_tinyblob(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``TINYBLOB`` (max 255 bytes)."""
        ...

    def supports_data_type_mysql_blob(self) -> bool:
        """Whether the bare ``BLOB`` variant is supported."""
        ...

    def format_data_type_mysql_blob(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``BLOB`` (max 65,535 bytes)."""
        ...

    def supports_data_type_mysql_mediumblob(self) -> bool:
        """Whether ``MEDIUMBLOB`` is supported."""
        ...

    def format_data_type_mysql_mediumblob(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``MEDIUMBLOB`` (max 16,777,215 bytes)."""
        ...

    def supports_data_type_mysql_longblob(self) -> bool:
        """Whether ``LONGBLOB`` is supported."""
        ...

    def format_data_type_mysql_longblob(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``LONGBLOB`` (max 4,294,967,295 bytes)."""
        ...

    # --- TEXT size variants ---

    def supports_data_type_mysql_tinytext(self) -> bool:
        """Whether ``TINYTEXT`` is supported."""
        ...

    def format_data_type_mysql_tinytext(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``TINYTEXT`` (max 255 bytes)."""
        ...

    def supports_data_type_mysql_text(self) -> bool:
        """Whether the bare ``TEXT`` variant is supported."""
        ...

    def format_data_type_mysql_text(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``TEXT`` (max 65,535 bytes)."""
        ...

    def supports_data_type_mysql_mediumtext(self) -> bool:
        """Whether ``MEDIUMTEXT`` is supported."""
        ...

    def format_data_type_mysql_mediumtext(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``MEDIUMTEXT`` (max 16,777,215 bytes)."""
        ...

    def supports_data_type_mysql_longtext(self) -> bool:
        """Whether ``LONGTEXT`` is supported."""
        ...

    def format_data_type_mysql_longtext(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``LONGTEXT`` (max 4,294,967,295 bytes)."""
        ...

    # --- remaining MySQL-only types ---

    def supports_data_type_mysql_bit(self) -> bool:
        """Whether ``BIT(n)`` is supported."""
        ...

    def format_data_type_mysql_bit(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``BIT`` / ``BIT(n)`` — a bit string, not a boolean."""
        ...

    def supports_data_type_mysql_year(self) -> bool:
        """Whether ``YEAR`` is supported."""
        ...

    def format_data_type_mysql_year(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``YEAR`` / ``YEAR(n)``."""
        ...

    def supports_data_type_mysql_binary(self) -> bool:
        """Whether the fixed-length byte-string type is supported."""
        ...

    def format_data_type_mysql_binary(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``BINARY`` / ``BINARY(n)``.

        The lengthless ``BINARY`` is a real column and really is one byte
        wide: MySQL's manual defines the omitted *M* as 1. A concept whose own
        width is fixed therefore does not come through here.
        """
        ...

    def supports_data_type_mysql_varbinary(self) -> bool:
        """Whether the variable-length byte-string type is supported."""
        ...

    def format_data_type_mysql_varbinary(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``VARBINARY(n)``.

        Always with the length: ``VARBINARY``'s grammar is ``VARBINARY(M)`` with
        *M* mandatory, so the lengthless form is a syntax error.
        """
        ...

    def supports_data_type_mysql_uuid(self) -> bool:
        """Whether the UUID substitute — a 16-byte column — is supported."""
        ...

    def format_data_type_mysql_uuid(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``BINARY(16)`` — MySQL's storage for a UUID.

        MySQL has no UUID type; a UUID is 128 bits and is kept as those 16 raw
        bytes in a fixed-length column.
        """
        ...

    def supports_data_type_mysql_enum(self) -> bool:
        """Whether ``ENUM('a','b')`` with charset/collation is supported."""
        ...

    def format_data_type_mysql_enum(self, expr: Any) -> Tuple[str, tuple]:
        """Render ``ENUM(...)`` with its optional ``CHARACTER SET`` /
        ``COLLATE``."""
        ...


@runtime_checkable
class MySQLJSONFunctionSupport(JSONSupport, Protocol):
    """MySQL JSON function protocol.

    Feature Source: MySQL 5.7+

    MySQL JSON functions:
    - JSON_ARRAY, JSON_OBJECT
    - JSON_EXTRACT, JSON_SET, JSON_REMOVE
    - JSON_SEARCH, JSON_CONTAINS, JSON_KEYS

    Official Documentation:
    - JSON Functions: https://dev.mysql.com/doc/refman/8.0/en/json-functions.html

    Version Requirements:
    - JSON type: MySQL 5.7+
    - JSONTABLE: MySQL 8.0.4+
    """

    def supports_json_type(self) -> bool:
        """Whether JSON data type is supported (MySQL 5.7+)."""
        ...

    def supports_json_path(self) -> bool:
        """Whether a JSON path can be read on this server (MySQL 5.7.0+).

        Declared separately from supports_json_type because the two versions
        differ: JSON_EXTRACT arrived in 5.7.0 and the JSON type in 5.7.8, so a
        server can read a path with nothing to store the document in.
        """
        ...

    def format_json_function_expression(self, expr) -> Tuple[str, tuple]:
        """Render a JSON path with JSON_EXTRACT / JSON_UNQUOTE."""
        ...

    def format_json_arrow_expression(self, expr) -> Tuple[str, tuple]:
        """Render a JSON path with the -> and ->> operators."""
        ...

    def format_mysql_json_table_expression(self, expr: "MySQLJSONTableExpression") -> Tuple[str, tuple]:
        """Render a JSON_TABLE query."""
        ...

    def supports_json_merge_patch(self) -> bool:
        """Whether JSON_MERGE_PATCH is supported (MySQL 8.0.3+)."""
        ...

    def supports_json_table(self) -> bool:
        """Whether JSON_TABLE is supported (MySQL 8.0.4+)."""
        ...

    def format_mysql_json_extract_expression(self, expr: "MySQLJSONExtractExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONExtractExpression node."""
        ...

    def format_mysql_json_unquote_expression(self, expr: "MySQLJSONUnquoteExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONUnquoteExpression node.

        Args:
            expr: MySQLJSONUnquoteExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_json_object_expression(self, expr: "MySQLJSONObjectExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONObjectExpression node."""
        ...

    def format_mysql_json_array_expression(self, expr: "MySQLJSONArrayExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONArrayExpression node."""
        ...

    def format_mysql_json_contains_expression(self, expr: "MySQLJSONContainsExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONContainsExpression node.

        Args:
            target: JSON document or column to search in
            candidate: JSON value to search for
            path: Optional path within the target document

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_json_set_expression(self, expr: "MySQLJSONSetExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONSetExpression node.

        Args:
            expr: MySQLJSONSetExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_json_remove_expression(self, expr: "MySQLJSONRemoveExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONRemoveExpression node.

        Args:
            expr: MySQLJSONRemoveExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_json_type_expression(self, expr: "MySQLJSONTypeExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONTypeExpression node.

        Args:
            expr: MySQLJSONTypeExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_json_valid_expression(self, expr: "MySQLJSONValidExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONValidExpression node.

        Args:
            expr: MySQLJSONValidExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_json_search_expression(self, expr: "MySQLJSONSearchExpression") -> Tuple[str, tuple]:
        """Format a MySQLJSONSearchExpression node.

        Args:
            expr: MySQLJSONSearchExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLSpatialSupport(Protocol):
    """MySQL spatial data type protocol.

    Feature Source: MySQL 5.7+ with InnoDB, all versions with MyISAM

    MySQL spatial features:
    - SPATIAL data types: GEOMETRY, POINT, LINESTRING, POLYGON, etc.
    - Spatial indexes (only for MyISAM with NOT NULL)
    - SPATIAL KEY/MULTIPLE KEY for indexes

    Official Documentation:
    - Spatial Data Types: https://dev.mysql.com/doc/refman/8.0/en/spatial-type.html

    Version Requirements:
    - Basic spatial types: MySQL 5.7+ (InnoDB), all versions (MyISAM)
    - Spatial index restrictions: MySQL 5.7.5+ for correct SRID handling
    """

    def supports_spatial_index(self) -> bool:
        """Whether SPATIAL index is supported."""
        ...

    def supports_geojson(self) -> bool:
        """Whether GeoJSON functions (ST_AsGeoJSON) are supported (MySQL 5.7+)."""
        ...

    def supports_geometry_type(self) -> bool:
        """Whether GEOMETRY type is supported."""
        ...

    def supports_point_type(self) -> bool:
        """Whether POINT type is supported."""
        ...

    def supports_curve_type(self) -> bool:
        """Whether curve types (LINESTRING, MULTILINESTRING) are supported."""
        ...

    def supports_surface_type(self) -> bool:
        """Whether surface types (POLYGON, MULTIPOLYGON) are supported."""
        ...

    def supports_geometry_collection_type(self) -> bool:
        """Whether GEOMETRYCOLLECTION is supported."""
        ...

    def format_mysql_spatial_literal_expression(self, expr: "MySQLSpatialLiteralExpression") -> Tuple[str, tuple]:
        """Format a MySQLSpatialLiteralExpression node.

        Args:
            expr: MySQLSpatialLiteralExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_geom_from_text_expression(self, expr: "MySQLSTGeomFromTextExpression") -> Tuple[str, tuple]:
        """Format a MySQLSTGeomFromTextExpression node.

        Args:
            expr: MySQLSTGeomFromTextExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_geom_from_wkb_expression(self, expr: "MySQLSTGeomFromWKBExpression") -> Tuple[str, tuple]:
        """Format a MySQLSTGeomFromWKBExpression node.

        Args:
            expr: MySQLSTGeomFromWKBExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_as_text_expression(self, expr: "MySQLSTAsTextExpression") -> Tuple[str, tuple]:
        """Format a MySQLSTAsTextExpression node.

        Args:
            expr: MySQLSTAsTextExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_as_geo_json_expression(self, expr: "MySQLSTAsGeoJSONExpression") -> Tuple[str, tuple]:
        """Format a MySQLSTAsGeoJSONExpression node.

        Args:
            expr: MySQLSTAsGeoJSONExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_distance_expression(self, expr: "MySQLSTDistanceExpression") -> Tuple[str, tuple]:
        """Format ST_Distance function call.

        Args:
            geom1: First geometry
            geom2: Second geometry

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_within_expression(self, expr: "MySQLSTWithinExpression") -> Tuple[str, tuple]:
        """Format ST_Within function call.

        Args:
            geom1: Geometry to test
            geom2: Geometry to test against

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_st_contains_expression(self, expr: "MySQLSTContainsExpression") -> Tuple[str, tuple]:
        """Format ST_Contains function call.

        Args:
            geom1: Geometry to test
            geom2: Geometry to test against

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_create_spatial_index_statement(
        self, expr: "MySQLCreateSpatialIndexStatement"
    ) -> Tuple[str, tuple]:
        """Format a MySQLCreateSpatialIndexStatement node.

        Args:
            expr: MySQLCreateSpatialIndexStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLVectorSupport(Protocol):
    """MySQL vector data type protocol.

    Feature Source: MySQL 8.0+ (optional feature in 8.0.16+, GA in 8.0.17+)

    MySQL vector features:
    - VECTOR data type for embedding vectors
    - Vector operations and functions

    Official Documentation:
    - Vector Type: https://dev.mysql.com/doc/refman/8.0/en/vector-type.html

    Version Requirements:
    - VECTOR type: MySQL 8.0.16+ (experimental), 8.0.17+ (GA)
    """

    def supports_vector_type(self) -> bool:
        """Whether VECTOR data type is supported (MySQL 8.0.17+)."""
        ...

    def supports_vector_index(self) -> bool:
        """Whether vector index is supported (MySQL 8.0.17+)."""
        ...

    def get_max_vector_dimension(self) -> int:
        """Get the maximum supported vector dimension.

        Returns:
            Maximum number of dimensions supported for VECTOR type
        """
        ...

    def format_mysql_vector_expression(self, expr: "MySQLVectorExpression") -> Tuple[str, tuple]:
        """Format vector literal from a list of float values.

        Args:
            values: List of float values representing the vector

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_string_to_vector_expression(self, expr: "MySQLStringToVectorExpression") -> Tuple[str, tuple]:
        """Format a MySQLStringToVectorExpression node.

        Args:
            expr: MySQLStringToVectorExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_vector_to_string_expression(self, expr: "MySQLVectorToStringExpression") -> Tuple[str, tuple]:
        """Format a MySQLVectorToStringExpression node.

        Args:
            expr: MySQLVectorToStringExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_vector_dim_expression(self, expr: "MySQLVectorDimExpression") -> Tuple[str, tuple]:
        """Format a MySQLVectorDimExpression node.

        Args:
            expr: MySQLVectorDimExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_distance_euclidean_expression(self, expr: "MySQLDistanceEuclideanExpression") -> Tuple[str, tuple]:
        """Format EUCLIDEAN_DISTANCE function call.

        Args:
            vector1: First vector
            vector2: Second vector

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_distance_cosine_expression(self, expr: "MySQLDistanceCosineExpression") -> Tuple[str, tuple]:
        """Format COSINE_DISTANCE function call.

        Args:
            vector1: First vector
            vector2: Second vector

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_distance_dot_expression(self, expr: "MySQLDistanceDotExpression") -> Tuple[str, tuple]:
        """Format DOT_PRODUCT function call.

        Args:
            vector1: First vector
            vector2: Second vector

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_mysql_create_vector_index_statement(self, expr: "MySQLCreateVectorIndexStatement") -> Tuple[str, tuple]:
        """Format a MySQLCreateVectorIndexStatement node.

        Args:
            expr: MySQLCreateVectorIndexStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLFullTextSearchSupport(IndexObjectSupport, Protocol):
    """MySQL full-text search protocol.

    Note: Most interfaces are defined in generic IndexObjectSupport protocol.
    This protocol only defines MySQL-specific interfaces.

    Feature Source: MySQL 5.6+

    MySQL full-text features:
    - FULLTEXT index on CHAR, VARCHAR, TEXT columns
    - FULLTEXT index on multiple columns
    - Natural language, Boolean, Query expansion modes
    - IN NATURAL LANGUAGE MODE, IN BOOLEAN MODE, WITH QUERY EXPANSION
    - Stopwords, minimum word length

    Official Documentation:
    - Full-Text Search Functions: https://dev.mysql.com/doc/refman/8.0/en/fulltext-search.html

    Version Requirements:
    - FULLTEXT index: MySQL 5.6+ (InnoDB), all versions (MyISAM)
    - FULLTEXT parser: MySQL 5.1+
    - IN BOOLEAN MODE: MySQL 5.6+
    - WITH QUERY EXPANSION: MySQL 5.6.7+
    """

    def supports_fulltext_index(self) -> bool:
        """Whether FULLTEXT index is supported (MySQL 5.6+ InnoDB)."""
        ...

    def supports_fulltext_search(self) -> bool:
        """Whether ``MATCH ... AGAINST`` querying is supported (MySQL 5.6+).

        MySQL couples DDL and query capabilities — a FULLTEXT index
        enables MATCH ... AGAINST. This delegates to
        :meth:`supports_fulltext_index`.
        """
        ...

    def supports_fulltext_parser(self) -> bool:
        """Whether custom full-text parser plugins are supported (MySQL 5.1+)."""
        ...

    def supports_fulltext_query_expansion(self) -> bool:
        """Whether query expansion mode is supported (MySQL 5.6.7+)."""
        ...

    def format_mysql_match_against_expression(self, expr: "MySQLMatchAgainstExpression") -> Tuple[str, tuple]:
        """Format a MySQLMatchAgainstExpression node."""
        ...

    def format_mysql_fulltext_index_options_expression(
        self, expr: "MySQLFulltextIndexOptionsExpression"
    ) -> Tuple[str, tuple]:
        """Format a MySQLFulltextIndexOptionsExpression node.

        Args:
            expr: MySQLFulltextIndexOptionsExpression instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLLockingSupport(LockingSupport, Protocol):
    """MySQL row-level locking protocol.

    Feature Source: MySQL native (FOR UPDATE all versions, FOR SHARE MySQL 8.0+)

    MySQL locking features beyond SQL standard:
    - FOR SHARE: Shared lock (MySQL 8.0+, replaces LOCK IN SHARE MODE)
    - NOWAIT: Fail immediately if rows are locked (MySQL 8.0+)
    - SKIP LOCKED: Skip locked rows (MySQL 8.0+)

    Note: MySQL does NOT support PostgreSQL's FOR NO KEY UPDATE or
    FOR KEY SHARE lock strengths.

    Official Documentation:
    - SELECT ... FOR UPDATE: https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html
    - LOCK IN SHARE MODE: https://dev.mysql.com/doc/refman/8.0/en/innodb-locking-reads.html

    Version Requirements:
    - FOR UPDATE: All MySQL versions
    - FOR SHARE (replacing LOCK IN SHARE MODE): MySQL 8.0+
    - NOWAIT: MySQL 8.0+
    - SKIP LOCKED: MySQL 8.0+
    """

    def supports_for_share(self) -> bool:
        """Whether FOR SHARE clause is supported (MySQL 8.0+)."""
        ...

    def supports_for_update_nowait(self) -> bool:
        """Whether FOR UPDATE NOWAIT is supported (MySQL 8.0+)."""
        ...

    def supports_for_update_skip_locked(self) -> bool:
        """Whether FOR UPDATE SKIP LOCKED is supported (MySQL 8.0+)."""
        ...

    def format_for_update_clause(self, expr: "ForUpdateClause") -> Tuple[str, tuple]:
        """Format MySQL-specific FOR UPDATE clause.

        Args:
            clause: ForUpdateClause instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLModifyColumnSupport(Protocol):
    """MySQL MODIFY COLUMN and CHANGE COLUMN protocol.

    Feature Source: MySQL native (not SQL standard)

    MySQL ALTER TABLE features beyond SQL standard:
    - MODIFY COLUMN: Redefine a column with new specification (name unchanged)
    - CHANGE COLUMN: Rename and redefine a column in one operation
    - FIRST/AFTER: Column positioning within the table

    Official Documentation:
    - ALTER TABLE: https://dev.mysql.com/doc/refman/8.0/en/alter-table.html

    Version Requirements:
    - MODIFY COLUMN: All MySQL versions
    - CHANGE COLUMN: All MySQL versions
    """

    def supports_modify_column(self) -> bool:
        """Whether MODIFY COLUMN is supported."""
        ...

    def supports_change_column(self) -> bool:
        """Whether CHANGE COLUMN is supported."""
        ...

    def format_modify_column_action(self, expr: "ModifyColumnAction") -> Tuple[str, tuple]:
        """Format MODIFY COLUMN action for ALTER TABLE.

        Args:
            action: ModifyColumnAction action instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_change_column_action(self, expr: "ChangeColumnAction") -> Tuple[str, tuple]:
        """Format CHANGE COLUMN action for ALTER TABLE.

        Args:
            action: ChangeColumnAction action instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLJsonDualityViewSupport(Protocol):
    """MySQL JSON Duality View protocol (MySQL 9.7+).

    Feature Source: MySQL 9.7.0 (2026-04-21)

    JSON Duality Views provide a document-relational duality layer:
    - CREATE JSON RELATIONAL DUALITY VIEW with JSON_DUALITY_OBJECT
    - WITH(INSERT,UPDATE,DELETE) annotations per object level
    - DML via single JSON `data` column
    - Optimistic locking via _metadata.etag on UPDATE

    Official Documentation:
    - JSON Duality Views: https://dev.mysql.com/doc/refman/9.7/en/json-duality-views.html

    Version Requirements:
    - JSON Duality Views: MySQL 9.7.0+
    """

    def supports_json_duality_view(self) -> bool:
        """Whether JSON Duality Views are supported (MySQL 9.7+)."""
        ...

    def supports_json_duality_view_dml(self) -> bool:
        """Whether DML on JSON Duality Views is supported (MySQL 9.7+)."""
        ...

    def format_create_json_duality_view_statement(
        self, expr: "MySQLCreateJsonDualityViewStatement"
    ) -> Tuple[str, tuple]:
        """Format CREATE JSON RELATIONAL DUALITY VIEW statement.

        Args:
            expr: MySQLCreateJsonDualityViewStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)
        """
        ...

    def format_drop_json_duality_view_statement(self, expr: "MySQLDropJsonDualityViewStatement") -> Tuple[str, tuple]:
        """Format DROP VIEW statement for a JSON Duality View."""
        ...

    def format_mysql_duality_object_select_expression(self, expr: "MySQLDualityObjectSelectExpression") -> str:
        """Format SELECT JSON_DUALITY_OBJECT(...) FROM table clause."""
        ...

    def format_mysql_duality_object_body_expression(self, expr: "MySQLDualityObjectBodyExpression") -> str:
        """Format JSON_DUALITY_OBJECT(...) body."""
        ...

    def format_mysql_nested_duality_expression(self, expr: "MySQLNestedDualityExpression") -> str:
        """Format nested JSON_ARRAYAGG(JSON_DUALITY_OBJECT(...)) subquery."""
        ...


@runtime_checkable
class MySQLOptimizerHintSupport(Protocol):
    """MySQL optimizer hint protocol.

    Feature Source: MySQL 5.7+ (hint syntax), MySQL 9.7+ (hypergraph optimizer)

    Supports per-statement optimizer hints using /*+ ... */ syntax,
    including SET_VAR hints for controlling optimizer switches.

    Official Documentation:
    - Optimizer Hints: https://dev.mysql.com/doc/refman/8.0/en/optimizer-hints.html
    - SET_VAR: https://dev.mysql.com/doc/refman/8.0/en/optimizer-hints.html#optimizer-hints-set-var

    Version Requirements:
    - Optimizer hints: MySQL 5.7+
    - SET_VAR hint: MySQL 8.0+
    - Hypergraph optimizer: MySQL 9.7+ (Community Edition)
    """

    def supports_optimizer_hint(self) -> bool:
        """Whether optimizer hints (/*+ ... */) are supported."""
        ...

    def supports_hypergraph_optimizer(self) -> bool:
        """Whether the hypergraph optimizer is available (MySQL 9.7+)."""
        ...

    def format_mysql_optimizer_hint_expression(self, expr: "MySQLOptimizerHintExpression") -> Tuple[str, tuple]:
        """Format optimizer hint expression.

        Args:
            expr: MySQLOptimizerHintExpression instance

        Returns:
            Tuple of (SQL hint string, parameters tuple)
        """
        ...


@runtime_checkable
class MySQLIndexHintSupport(Protocol):
    """MySQL old-style index hint protocol (``tbl USE|FORCE|IGNORE INDEX ...``).

    Feature Source: MySQL 8.4 Reference Manual §10.9.4; MariaDB's manual
    documents the same spelling of the hint list attached to a table reference.

    No version requirement exists to check: both servers document the form
    unconditionally, so there is deliberately no ``supports_index_hint()``
    switch. Whether a dialect can render it is answered by whether it has the
    formatter, which the dispatch already reports as ``UnsupportedFeatureError``
    when it is absent.

    Phase 2 (the index-level ``/*+ INDEX(t i) */`` optimizer hints MySQL 8.4
    intends this form to be superseded by) is a different grammar and is not
    part of this protocol.

    Official Documentation:
    - Index hints: https://dev.mysql.com/doc/refman/8.4/en/index-hints.html
    """

    def format_mysql_index_hinted_relation(
        self, expr: "MySQLIndexHintedRelationRef"
    ) -> Tuple[str, tuple]:
        """Format a table reference followed by its old-style index hints."""
        ...


@runtime_checkable
class MySQLRenameTableSupport(Protocol):
    """MySQL RENAME TABLE support protocol.

    Feature Source: MySQL 5.0+

    MySQL supports atomic multi-table renames in a single statement:

        RENAME TABLE t1 TO t2 [, t3 TO t4, ...]

    Both ends of each pair are schema objects, so the two may name different
    databases on the same server.

    Official Documentation:
    - RENAME TABLE: https://dev.mysql.com/doc/refman/8.0/en/rename-table.html
    """

    def supports_rename_table(self) -> bool:
        """Whether RENAME TABLE is supported."""
        ...

    def supports_multi_table_rename(self) -> bool:
        """Whether multiple rename pairs in one statement are supported."""
        ...

    def supports_cross_database_rename(self) -> bool:
        """Whether one RENAME TABLE may move a table between two databases.

        MySQL accepts ``RENAME TABLE `a`.`t` TO `b`.`t`` and applies it
        atomically, provided both databases live on the same server.
        """
        ...

    def format_mysql_rename_table_statement(self, expr: "MySQLRenameTableStatement") -> Tuple[str, tuple]:
        """Format a MySQL RENAME TABLE statement."""
        ...


@runtime_checkable
class MySQLTableStatementSupport(Protocol):
    """MySQL TABLE statement / VALUES constructor support protocol.

    Feature Source: MySQL 8.0.19+

    Official Documentation:
    - TABLE statement: https://dev.mysql.com/doc/refman/8.0/en/table.html
    - VALUES statement: https://dev.mysql.com/doc/refman/8.0/en/values.html
    """

    def supports_table_statement(self) -> bool:
        """Whether the TABLE statement is supported."""
        ...

    def supports_values_table_constructor(self) -> bool:
        """Whether VALUES as a table value constructor is supported."""
        ...

    def format_mysql_table_statement(self, expr: "MySQLTableStatement") -> Tuple[str, tuple]:
        """Format a TABLE statement."""
        ...

    def format_mysql_values_expression(self, expr: "MySQLValuesExpression") -> Tuple[str, tuple]:
        """Format a VALUES table value constructor."""
        ...


@runtime_checkable
class MySQLAlterTableModifierSupport(Protocol):
    """MySQL's ``ALTER TABLE ... ALGORITHM=..., LOCK=...`` support protocol.

    Feature source: MySQL 8.0 Reference Manual §15.1.9 (grammar) and §17.12
    (online DDL; ``ALGORITHM=INSTANT`` from 8.0.12, and ``LOCK=DEFAULT`` only
    for instant operations).
    """

    def supports_alter_table_algorithm(self) -> bool:
        """Whether the ``ALGORITHM`` alter_option is available."""
        ...

    def supports_alter_table_algorithm_instant(self) -> bool:
        """Whether ``ALGORITHM=INSTANT`` is available (8.0.12+)."""
        ...

    def supports_alter_table_lock(self) -> bool:
        """Whether the ``LOCK`` alter_option is available."""
        ...

    def format_mysql_alter_table_statement(self, expr: "MySQLAlterTableStatement") -> Tuple[str, tuple]:
        """Format a MySQL ALTER TABLE with execution modifiers."""
        ...


@runtime_checkable
class MySQLMaintenanceSupport(Protocol):
    """MySQL whole-table maintenance statements support protocol.

    Feature Source: MySQL native

    Covers ANALYZE / CHECK / CHECKSUM / OPTIMIZE / REPAIR TABLE (whole-table,
    distinct from the partition-level variants).

    Official Documentation:
    - Table maintenance: https://dev.mysql.com/doc/refman/8.0/en/table-maintenance-sql.html
    """

    def supports_analyze_table(self) -> bool:
        """Whether ANALYZE TABLE is supported."""
        ...

    def supports_check_table(self) -> bool:
        """Whether CHECK TABLE is supported."""
        ...

    def supports_checksum_table(self) -> bool:
        """Whether CHECKSUM TABLE is supported."""
        ...

    def supports_optimize_table(self) -> bool:
        """Whether OPTIMIZE TABLE is supported."""
        ...

    def supports_repair_table(self) -> bool:
        """Whether REPAIR TABLE is supported."""
        ...

    def format_mysql_analyze_table_statement(self, expr: "MySQLAnalyzeTableStatement") -> Tuple[str, tuple]:
        """Format ``ANALYZE TABLE``."""
        ...

    def format_mysql_optimize_table_statement(self, expr: "MySQLOptimizeTableStatement") -> Tuple[str, tuple]:
        """Format ``OPTIMIZE TABLE``."""
        ...

    def format_mysql_check_table_statement(self, expr: "MySQLCheckTableStatement") -> Tuple[str, tuple]:
        """Format ``CHECK TABLE`` with its optional modes."""
        ...

    def format_mysql_checksum_table_statement(self, expr: "MySQLChecksumTableStatement") -> Tuple[str, tuple]:
        """Format ``CHECKSUM TABLE`` with its optional mode."""
        ...

    def format_mysql_repair_table_statement(self, expr: "MySQLRepairTableStatement") -> Tuple[str, tuple]:
        """Format ``REPAIR TABLE`` with its optional modes."""
        ...


@runtime_checkable
class MySQLRoutineSupport(Protocol):
    """MySQL stored routine support protocol.

    Feature Source: MySQL 5.0+

    Covers CREATE/DROP PROCEDURE, CREATE/DROP FUNCTION (stored), and CALL.

    Official Documentation:
    - Stored routines: https://dev.mysql.com/doc/refman/8.0/en/stored-programs-views.html
    - CALL: https://dev.mysql.com/doc/refman/8.0/en/call.html
    """

    def supports_procedure(self) -> bool:
        """Whether stored procedures are supported."""
        ...

    def supports_stored_function(self) -> bool:
        """Whether stored functions are supported."""
        ...

    def supports_call(self) -> bool:
        """Whether CALL is supported."""
        ...

    def format_mysql_create_procedure_statement(self, expr: "MySQLCreateProcedureStatement") -> Tuple[str, tuple]:
        """Format CREATE PROCEDURE."""
        ...

    def format_mysql_drop_procedure_statement(self, expr: "MySQLDropProcedureStatement") -> Tuple[str, tuple]:
        """Format DROP PROCEDURE."""
        ...

    def format_mysql_create_function_statement(self, expr: "MySQLCreateFunctionStatement") -> Tuple[str, tuple]:
        """Format CREATE FUNCTION (stored function)."""
        ...

    def format_mysql_drop_function_statement(self, expr: "MySQLDropFunctionStatement") -> Tuple[str, tuple]:
        """Format DROP FUNCTION."""
        ...

    def format_mysql_call_statement(self, expr: "MySQLCallStatement") -> Tuple[str, tuple]:
        """Format CALL."""
        ...


@runtime_checkable
class MySQLLoadXMLSupport(Protocol):
    """MySQL LOAD XML statement support protocol.

    Feature Source: MySQL 5.0+

    Official Documentation:
    - LOAD XML: https://dev.mysql.com/doc/refman/8.0/en/load-xml.html
    """

    def supports_load_xml(self) -> bool:
        """Whether LOAD XML is supported."""
        ...

    def format_mysql_load_xml_statement(self, expr: "MySQLLoadXMLStatement") -> Tuple[str, tuple]:
        """Format a LOAD XML statement."""
        ...


@runtime_checkable
class MySQLAdminCommandSupport(Protocol):
    """MySQL administrative / utility command support protocol.

    Feature Source: MySQL native (instance administration)

    Covers FLUSH, RESET, CACHE INDEX, LOAD INDEX INTO CACHE, INSTALL /
    UNINSTALL COMPONENT / PLUGIN, CLONE, RESTART, BINLOG, HANDLER, DO,
    KILL, SHUTDOWN, HELP, and account management (CREATE/DROP USER, GRANT,
    REVOKE).

    Official Documentation:
    - Administrative statements: https://dev.mysql.com/doc/refman/8.0/en/sql-statements.html#sql-statements-administrative
    """

    def supports_flush(self) -> bool:
        ...

    def format_mysql_flush_statement(self, expr: "MySQLFlushStatement") -> Tuple[str, tuple]:
        ...

    def supports_reset(self) -> bool:
        ...

    def format_mysql_reset_statement(self, expr: "MySQLResetStatement") -> Tuple[str, tuple]:
        ...

    def supports_cache_index(self) -> bool:
        ...

    def format_mysql_cache_index_statement(self, expr: "MySQLCacheIndexStatement") -> Tuple[str, tuple]:
        ...

    def supports_load_index_into_cache(self) -> bool:
        ...

    def format_mysql_load_index_into_cache_statement(
        self, expr: "MySQLLoadIndexIntoCacheStatement"
    ) -> Tuple[str, tuple]:
        ...

    def supports_install_component(self) -> bool:
        ...

    def format_mysql_install_component_statement(self, expr: "MySQLInstallComponentStatement") -> Tuple[str, tuple]:
        ...

    def supports_uninstall_component(self) -> bool:
        ...

    def format_mysql_uninstall_component_statement(
        self, expr: "MySQLUninstallComponentStatement"
    ) -> Tuple[str, tuple]:
        ...

    def supports_install_plugin(self) -> bool:
        ...

    def format_mysql_install_plugin_statement(self, expr: "MySQLInstallPluginStatement") -> Tuple[str, tuple]:
        ...

    def supports_uninstall_plugin(self) -> bool:
        ...

    def format_mysql_uninstall_plugin_statement(self, expr: "MySQLUninstallPluginStatement") -> Tuple[str, tuple]:
        ...

    def supports_clone(self) -> bool:
        ...

    def format_mysql_clone_statement(self, expr: "MySQLCloneStatement") -> Tuple[str, tuple]:
        ...

    def supports_restart(self) -> bool:
        ...

    def format_mysql_restart_statement(self, expr: "MySQLRestartStatement") -> Tuple[str, tuple]:
        ...

    def supports_binlog(self) -> bool:
        ...

    def format_mysql_binlog_statement(self, expr: "MySQLBinlogStatement") -> Tuple[str, tuple]:
        ...

    def supports_handler(self) -> bool:
        ...

    def format_mysql_handler_open_statement(self, expr: "MySQLHandlerOpenStatement") -> Tuple[str, tuple]:
        ...

    def format_mysql_handler_read_statement(self, expr: "MySQLHandlerReadStatement") -> Tuple[str, tuple]:
        ...

    def format_mysql_handler_close_statement(self, expr: "MySQLHandlerCloseStatement") -> Tuple[str, tuple]:
        ...

    def supports_do(self) -> bool:
        ...

    def format_mysql_do_statement(self, expr: "MySQLDoStatement") -> Tuple[str, tuple]:
        ...

    def supports_kill(self) -> bool:
        ...

    def format_mysql_kill_statement(self, expr: "MySQLKillStatement") -> Tuple[str, tuple]:
        ...

    def supports_shutdown(self) -> bool:
        ...

    def format_mysql_shutdown_statement(self, expr: "MySQLShutdownStatement") -> Tuple[str, tuple]:
        ...

    def supports_help(self) -> bool:
        ...

    def format_mysql_help_statement(self, expr: "MySQLHelpStatement") -> Tuple[str, tuple]:
        ...

    def supports_create_user(self) -> bool:
        ...

    def format_mysql_create_user_statement(self, expr: "MySQLCreateUserStatement") -> Tuple[str, tuple]:
        ...

    def supports_drop_user(self) -> bool:
        ...

    def format_mysql_drop_user_statement(self, expr: "MySQLDropUserStatement") -> Tuple[str, tuple]:
        ...

    def supports_grant(self) -> bool:
        ...

    def format_mysql_grant_statement(self, expr: "MySQLGrantStatement") -> Tuple[str, tuple]:
        ...

    def supports_revoke(self) -> bool:
        ...

    def format_mysql_revoke_statement(self, expr: "MySQLRevokeStatement") -> Tuple[str, tuple]:
        ...


@runtime_checkable
class MySQLCharsetCollationSupport(Protocol):
    """Version-aware MySQL charset / collation / storage-engine support.

    Implementations expose the values available on the configured server
    version and validate user input against that whitelist.
    """

    def supported_charsets(self) -> FrozenSet[str]:
        """Character sets available on the configured server version."""
        ...

    def validate_charset_name(self, name: object) -> str:
        """Return the normalized charset name or raise ``ValueError``."""
        ...

    def supported_collations(self, charset: Optional[str] = None) -> FrozenSet[str]:
        """Collations available on the configured server version."""
        ...

    def validate_collation_by_name(self, name: str) -> str:
        """Return the normalized collation name or raise ``ValueError``."""
        ...

    def supported_storage_engines(self) -> FrozenSet[str]:
        """Storage engines available on the configured server version."""
        ...

    def supports_storage_engine_innodb(self) -> bool:
        """Whether InnoDB is available on this server version."""
        ...

    def supports_storage_engine_myisam(self) -> bool:
        """Whether MyISAM is available on this server version."""
        ...

    def supports_storage_engine_memory(self) -> bool:
        """Whether MEMORY is available on this server version."""
        ...

    def supports_storage_engine_csv(self) -> bool:
        """Whether CSV is available on this server version."""
        ...

    def supports_storage_engine_archive(self) -> bool:
        """Whether ARCHIVE is available on this server version."""
        ...

    def supports_storage_engine_blackhole(self) -> bool:
        """Whether BLACKHOLE is available on this server version."""
        ...

    def supports_storage_engine_mrg_myisam(self) -> bool:
        """Whether MRG_MyISAM is available on this server version."""
        ...

    def supports_storage_engine_federated(self) -> bool:
        """Whether FEDERATED is available on this server version."""
        ...

    def supports_storage_engine_ndb(self) -> bool:
        """Whether NDB is available on this server version."""
        ...

    def supports_storage_engine_ndbcluster(self) -> bool:
        """Whether NDBCLUSTER is available on this server version."""
        ...

    def supports_storage_engine_example(self) -> bool:
        """Whether EXAMPLE is available on this server version."""
        ...

    def supports_storage_engine_performance_schema(self) -> bool:
        """Whether PERFORMANCE_SCHEMA is available as a storage engine."""
        ...

    def supports_storage_engine_temporary(self) -> bool:
        """Whether TEMPORARY is available on this server version."""
        ...

    def validate_storage_engine_name(self, name: object) -> str:
        """Return the canonical storage engine name or raise ``ValueError``."""
        ...


@runtime_checkable
class MySQLServerParametersSupport(Protocol):
    """Server and session parameters MySQL reports about itself.

    These are not capabilities: an operator can change them, so no version
    decides them. The backend reads the whole set once during adaptation
    (``SHOW SESSION VARIABLES``) and records it on the dialect; this protocol is
    how a caller asks what the server is actually doing rather than what it
    might do.

    Values are MySQL's own spellings (``ON`` / ``OFF`` / strings). A parameter
    the server did not report is absent from the record, never invented.
    """

    def server_parameters(self) -> dict:
        """Every recorded value, keyed by its MySQL variable name."""
        ...

    def explicit_defaults_for_timestamp(self) -> bool:
        """Whether TIMESTAMP columns hold only what a statement wrote.

        ``False`` means the table's first TIMESTAMP column carries an implicit
        ``DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP``, so an UPDATE
        rewrites a column it never names.
        """
        ...

    def sql_mode(self) -> Optional[str]:
        """The session's ``sql_mode`` in MySQL's spelling."""
        ...
