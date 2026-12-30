# src/rhosocial/activerecord/backend/impl/mysql/dialect.py
"""
MySQL backend SQL dialect implementation.

This dialect implements protocols for features that MySQL actually supports,
based on the MySQL version provided at initialization. Each ``*Support``
protocol is satisfied structurally -- by exposing the methods it declares --
rather than by inheriting it: a ``runtime_checkable`` protocol already answers
``isinstance`` for a structural match, so inheriting one would only add
ellipsis stubs to the MRO.
"""

from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.dialect.mixins import (
    # Named objects: each *NameMixin inherits NamespaceMixin, so they precede it.
    RelationSourceMixin,
    NamespaceMixin,
    TableObjectMixin,
    ViewObjectMixin,
    MaterializedViewObjectMixin,
    ForeignTableObjectMixin,
    IndexObjectMixin,
    SequenceObjectMixin,
    TriggerObjectMixin,
    RoutineObjectMixin,
    TypeObjectMixin,
    SynonymObjectMixin,
    SchemaNameMixin,
    DatabaseNameMixin,
    PropertyGraphNameMixin,
    CollationMixin,
    CTEMixin,

    WindowFunctionMixin,
    JSONMixin,

    ArrayMixin,
    ExplainMixin,
    GraphMixin,

    MergeMixin,

    TemporalTableMixin,
    UpsertMixin,
    LateralJoinMixin,
    JoinMixin,
    ViewMixin,
    IndexMixin,
    TableMixin,
    ConstraintMixin,
    TruncateMixin,
    LpadMixin,
    RepeatMixin,
    RpadMixin,
    TrimMixin,
    IntrospectionMixin,
    PartitionMixin,
    SubpartitionMaintenanceMixin,
    PredicateMixin,
    ExpressionMixin,
    DateTimeMixin,
    DQLMixin,
    DMLMixin,
    DDLColumnMixin,
    ColumnAttributeMixin,
    AutoIncrementColumnMixin,
    IdentityColumnMixin,
    UserDefinedTypeMixin,
    DomainMixin,
    TransactionControlMixin,
    SetOperationMixin,
)
from .suggestion import (
    MySQLBatchLimitsSuggestionMixin,
    MySQLColumnReorderSuggestionMixin,
    MySQLCreateTableLayoutSuggestionMixin,
    MySQLCreateTableSuggestionMixin,
    MySQLDropTableSuggestionMixin,
    MySQLAlterTableSuggestionMixin,
    MySQLPartitionAddSuggestionMixin,
    MySQLPartitionAnalyzeSuggestionMixin,
    MySQLPartitionAttachSuggestionMixin,
    MySQLPartitionBuildSuggestionMixin,
    MySQLPartitionCheckSuggestionMixin,
    MySQLPartitionCoalesceSuggestionMixin,
    MySQLPartitionDetachSuggestionMixin,
    MySQLPartitionDropSuggestionMixin,
    MySQLPartitionExchangeSuggestionMixin,
    MySQLPartitionMoveSuggestionMixin,
    MySQLPartitionOptimizeSuggestionMixin,
    MySQLPartitionRebuildSuggestionMixin,
    MySQLPartitionRemovePartitioningSuggestionMixin,
    MySQLPartitionRepairSuggestionMixin,
    MySQLPartitionRetentionSuggestionMixin,
    MySQLPartitionSchemeChangeSuggestionMixin,
    MySQLPartitionSplitSuggestionMixin,
    MySQLPartitionSubMergeSuggestionMixin,
    MySQLPartitionSubSplitSuggestionMixin,
    MySQLPartitionTableDropSuggestionMixin,
    MySQLPartitionTruncateSuggestionMixin,
    MySQLStringConcatenationSuggestionMixin,
    MySQLDataTypeSuggestionsMixin,
    MySQLDMLReturningSuggestionMixin,
    MySQLUpsertSuggestionMixin,
    MySQLExplainFormatSuggestionMixin,
    MySQLGeneratedKeySuggestionMixin,
    MySQLIndexTypeSuggestionMixin,
    MySQLTableConstraintChangeSuggestionMixin,
    MySQLTableIndexChangeSuggestionMixin,
    MySQLTableReshapeSuggestionMixin,
    MySQLStorageEngineSuggestionMixin,
    MySQLTextEncodingSuggestionMixin,
)
from .mixins import (
    MySQLNamespaceMixin,
    MySQLTransactionMixin,
    MySQLDMLOperationMixin,
    MySQLFullTextSearchMixin,
    MySQLTriggerMixin,
    MySQLTableMixin,
    MySQLAlterTableOptionsMixin,
    MySQLAlterTableActionsMixin,
    MySQLSetTypeMixin,
    MySQLJSONFunctionMixin,
    MySQLSpatialMixin,
    MySQLVectorMixin,
    MySQLIntrospectionMixin,
    MySQLLockingMixin,
    MySQLModifyColumnMixin,
    MySQLJsonDualityViewMixin,
    MySQLIndexMixin,
    MySQLIndexHintMixin,
    MySQLOptimizerHintMixin,
    MySQLPartitionMixin,
    MySQLPartitionMaintenanceMixin,
    MySQLPartitionSelectionMixin,
    MySQLTypeSupportMixin,
    MySQLRenameTableMixin,
    MySQLTruncateMixin,
    MySQLMaintenanceMixin,
    MySQLRoutineMixin,
    MySQLTableStatementMixin,
    MySQLAlterTableModifierMixin,
    MySQLLoadXMLLMixin,
    MySQLAdminCommandMixin,
    MySQLDateTimeMixin,
    MySQLCharsetCollationMixin,
    MySQLCTEMixin,
    MySQLWindowMixin,
    MySQLGroupingMixin,
    MySQLExplainMixin,
    MySQLDQLMixin,
    MySQLJoinMixin,
    MySQLSetOperationMixin,
    MySQLDDLColumnMixin,
    MySQLViewMixin,
    MySQLSchemaMixin,
    MySQLDatabaseMixin,
    MySQLConstraintMixin,
    MySQLGeneratedColumnMixin,
    MySQLFunctionMixin,
    MySQLColumnTypeMixin,
    MySQLLiteralValueMixin,
)
from .mixins.object_kind import require_kind
from .reserved_words import MYSQL_RESERVED_WORDS
from .show.dialect import MySQLShowDialectMixin

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.statements import (
        InsertStatement,
    )


class MySQLDialect(
    # Backend suggestions first: no core mixin may shadow their answers. Each
    # supported partition operation has its own mixin and method. Their shared
    # plan-reading base appears once in the C3 linearisation after the mixins.
    MySQLCreateTableSuggestionMixin,
    MySQLDropTableSuggestionMixin,
    MySQLAlterTableSuggestionMixin,
    MySQLPartitionAddSuggestionMixin,
    MySQLPartitionAnalyzeSuggestionMixin,
    MySQLPartitionAttachSuggestionMixin,
    MySQLPartitionBuildSuggestionMixin,
    MySQLPartitionCheckSuggestionMixin,
    MySQLPartitionCoalesceSuggestionMixin,
    MySQLPartitionDetachSuggestionMixin,
    MySQLPartitionDropSuggestionMixin,
    MySQLPartitionExchangeSuggestionMixin,
    MySQLPartitionMoveSuggestionMixin,
    MySQLPartitionOptimizeSuggestionMixin,
    MySQLPartitionRebuildSuggestionMixin,
    MySQLPartitionRemovePartitioningSuggestionMixin,
    MySQLPartitionRepairSuggestionMixin,
    MySQLPartitionRetentionSuggestionMixin,
    MySQLPartitionSplitSuggestionMixin,
    MySQLPartitionSubMergeSuggestionMixin,
    MySQLPartitionSubSplitSuggestionMixin,
    MySQLPartitionTableDropSuggestionMixin,
    MySQLPartitionTruncateSuggestionMixin,
    MySQLDMLReturningSuggestionMixin,
    MySQLUpsertSuggestionMixin,
    MySQLGeneratedKeySuggestionMixin,
    MySQLExplainFormatSuggestionMixin,
    MySQLIndexTypeSuggestionMixin,
    MySQLCreateTableLayoutSuggestionMixin,
    MySQLStorageEngineSuggestionMixin,
    MySQLTextEncodingSuggestionMixin,
    # Batch limits only add a method (nothing in core or the bases defines
    # ``suggest_batch_limits``), so their position is free; they stay with the
    # backend's other suggestions.
    MySQLBatchLimitsSuggestionMixin,
    # The four migration change points: column reorder, constraint/index
    # change and partition-scheme change. Their answers are backend-owned
    # suggestion mixins too, so they stay ahead of every core/base mixin; the
    # partition-scheme mixin delegates to the table-alter suggestion above.
    MySQLColumnReorderSuggestionMixin,
    MySQLTableConstraintChangeSuggestionMixin,
    MySQLTableIndexChangeSuggestionMixin,
    MySQLTableReshapeSuggestionMixin,
    MySQLPartitionSchemeChangeSuggestionMixin,
    # The bases below come in bundles: a backend mixin, then the core bundle
    # it stands in for. The backend's answer has to come first -- a mixin
    # placed after the class it overrides never wins -- so a new mixin goes
    # immediately before the core mixin it overrides, and the pairing is read
    # off the list. Two positions sit outside that pairing and are called out
    # where they occur: a mixin that overrides a method ``SQLDialectBase``
    # defines has to precede the base, and a mixin that subclasses a core
    # mixin has to precede it too (C3: a subclass precedes its base).
    # MySQL's tier-2 value literals (bytes X'...' and the quoted UUID text)
    # override format_literal, and this is the one base that defines it, so
    # the mixin is placed ahead of SQLDialectBase: a mixin placed after the
    # class it overrides never wins. Everything else about this mixin is the
    # base's own tiering, which super() reaches.
    MySQLLiteralValueMixin,
    SQLDialectBase,
    # MySQL's own namespace rules first, and before NamespaceMixin for the C3
    # reason: MySQLNamespaceMixin overrides supports_catalog,
    # supports_catalog_qualification, validate_namespace and
    # format_qualified_name, so it has to precede the mixin that supplies the
    # defaults it replaces. It comes before the *NameMixin classes too, because
    # those inherit NamespaceMixin and would otherwise win.
    MySQLNamespaceMixin,
    # MySQLTableStatementMixin comes before RelationSourceMixin, and not for
    # tidiness: both declare supports_values_table_constructor. Core's
    # RelationSourceMixin answers False because SQL Server has no VALUES table
    # source; this backend's answers from the MySQL version, since VALUES as a
    # table value constructor arrived in 8.0.19. Only the first in the list wins,
    # so with RelationSourceMixin first this backend reported False at every
    # version and `VALUES ROW(...)` was reported unsupported on a server that
    # has supported it since 8.0.19.
    MySQLTableStatementMixin,
    # Index hints attach to a table reference and append themselves to what
    # core's formatter produced, so this mixin precedes the mixin that supplies
    # format_named_relation: its super() call has to reach that implementation.
    MySQLIndexHintMixin,
    # Named objects: a statement now holds a schema object and asks it for its
    # own SQL, so each kind needs a formatter here. The *NameMixin classes all
    # derive from NamespaceMixin and therefore precede it (C3).
    RelationSourceMixin,
    TableObjectMixin,
    ViewObjectMixin,
    MaterializedViewObjectMixin,
    ForeignTableObjectMixin,
    IndexObjectMixin,
    SequenceObjectMixin,
    TriggerObjectMixin,
    RoutineObjectMixin,
    TypeObjectMixin,
    SynonymObjectMixin,
    SchemaNameMixin,
    DatabaseNameMixin,
    PropertyGraphNameMixin,
    NamespaceMixin,
    # MySQL-specific mixins (before generic mixins to override methods)
    MySQLDateTimeMixin,
    MySQLCharsetCollationMixin,
    MySQLCTEMixin,
    MySQLWindowMixin,
    MySQLGroupingMixin,
    MySQLExplainMixin,
    MySQLDQLMixin,
    MySQLJoinMixin,
    MySQLSetOperationMixin,
    MySQLDDLColumnMixin,
    MySQLViewMixin,
    MySQLSchemaMixin,
    MySQLDatabaseMixin,
    MySQLConstraintMixin,
    MySQLGeneratedColumnMixin,
    # Column types. The MySQL half states its own eighteen-entry table; there
    # is no generic table in core to compose, so it stands alone in C3. Nothing
    # else in this list can answer the column-type protocol, so it may move as
    # a unit without disturbing the order around it -- which is the reason for
    # not standing it next to MySQLTypeSupportMixin further down, where a
    # mistake would reorder the DDL formatters too. (The class attribute is
    # the version-independent answer; the one version-gated refusal lives in
    # MySQLColumnTypeMixin.suggested_column_types, so a dialect created at one
    # version cannot leak its answer into one created at another.)
    MySQLColumnTypeMixin,
    # The two auto-increment mechanisms are separate mixins, and their order
    # here is load-bearing. MySQLGeneratedColumnMixin declares the
    # parameterless AUTO_INCREMENT marker True; AutoIncrementColumnMixin supplies
    # the fail-closed default and the formatter that consults the probe, so it
    # must come after the MySQL declaration for the True to win. IdentityColumnMixin
    # supplies the SQL-standard identity clause's probes and formatter; MySQL
    # has no GENERATED ... AS IDENTITY grammar (every version measured refuses
    # it), so every one of its probes inherits the False default and an
    # identity request is refused by name. Mixing the mixin in, rather than
    # keeping a local format_identity_clause override, is what stops ALWAYS and
    # start/increment from being silently dropped into a bare AUTO_INCREMENT.
    AutoIncrementColumnMixin,
    IdentityColumnMixin,
    MySQLFunctionMixin,
    # ``TRIM``/``LPAD``/``RPAD``/``REPEAT`` are nodes with default formatters,
    # and MySQL spells all four natively (``TRIM([BOTH|LEADING|TRAILING] [chars]
    # FROM str)``, ``LPAD(str,len,padstr)``, ``RPAD``, ``REPEAT``), so the shared
    # defaults are the answer here and no override is needed.
    LpadMixin,
    RepeatMixin,
    RpadMixin,
    TrimMixin,
    # Generic mixins
    CollationMixin,
    CTEMixin,

    WindowFunctionMixin,
    MySQLJSONFunctionMixin,
    JSONMixin,

    ArrayMixin,
    ExplainMixin,
    GraphMixin,
    MySQLLockingMixin,

    MergeMixin,

    TemporalTableMixin,
    MySQLFullTextSearchMixin,
    MySQLTriggerMixin,
    MySQLDMLOperationMixin,
    UpsertMixin,
    LateralJoinMixin,
    JoinMixin,
    ViewMixin,
    # MySQLIndexMixin must precede core's IndexMixin: it replaces the CREATE
    # INDEX formatter to put ``USING <type>`` after the key parts, which is
    # where MySQL's grammar reads it.
    MySQLIndexMixin,
    IndexMixin,
    # No SequenceMixin here, and its absence is deliberate rather than an
    # oversight: MySQL has no sequence object. It numbers rows with AUTO_INCREMENT
    # columns, so CREATE / DROP / ALTER SEQUENCE is not a statement the server
    # parses -- and the core formatters never consult supports_sequence(), so
    # inheriting them would format well-formed SQL MySQL would refuse rather
    # than refuse it here. Leaving the mixin out makes the absence structural:
    # the dispatch finds no formatter and raises UnsupportedFeatureError naming
    # the dialect and the statement. SequenceObjectMixin above is kept, and is a
    # separate job: it names the object, so a Sequence is still accepted as an
    # identifier and Sequence(dialect, "s").to_sql() keeps formatting.
    MySQLPartitionMixin,
    MySQLPartitionMaintenanceMixin,
    MySQLPartitionSelectionMixin,
    PartitionMixin,
    SubpartitionMaintenanceMixin,
    MySQLTransactionMixin,
    # MySQLAlterTableModifierMixin comes before core's TableMixin: it formats
    # MySQL's own ALTER TABLE node and delegates the unmodified case to that
    # mixin's format_alter_table_statement through super().
    MySQLAlterTableModifierMixin,
    MySQLAlterTableOptionsMixin,
    MySQLAlterTableActionsMixin,
    MySQLTableMixin,
    MySQLRenameTableMixin,
    TableMixin,
    MySQLTruncateMixin,
    TruncateMixin,
    ConstraintMixin,
    MySQLSetTypeMixin,
    MySQLSpatialMixin,
    MySQLVectorMixin,
    MySQLIntrospectionMixin,
    MySQLShowDialectMixin,
    MySQLModifyColumnMixin,
    MySQLJsonDualityViewMixin,
    MySQLStringConcatenationSuggestionMixin,
    MySQLDataTypeSuggestionsMixin,
    MySQLTypeSupportMixin,
    UserDefinedTypeMixin,
    DomainMixin,
    MySQLOptimizerHintMixin,
    MySQLMaintenanceMixin,
    MySQLRoutineMixin,
    MySQLLoadXMLLMixin,
    MySQLAdminCommandMixin,
    IntrospectionMixin,
    PredicateMixin,
    ExpressionMixin,
    DateTimeMixin,
    DQLMixin,
    DMLMixin,
    DDLColumnMixin,
    ColumnAttributeMixin,
    TransactionControlMixin,
    SetOperationMixin,
    # No AlterTableModifierMixin here: the generic mixin was folded into
    # TableMixin, which is above and carries its probes. The reason that entry
    # existed is still the reason it is absent now -- the probes must come from
    # a mixin's own methods, not a protocol's stub methods, or
    # supports_add_column_if_not_exists() and its siblings resolve to None,
    # which the suite rejects as a non-boolean. MySQL's own answer to
    # supports_drop_constraint_if_exists() lives in MySQLConstraintMixin, which
    # precedes TableMixin, so its False keeps winning over the generic default.
):
    """
    MySQL dialect implementation that adapts to the MySQL version.

    MySQL features and support based on version:
    - JSON operations (since 5.7.8)
    - Window functions (since 8.0.0)
    - CTEs (Common Table Expressions) (since 8.0.0)
    - LATERAL JOIN (since 8.0.14)
    - Array types (no native support, handled via JSON)
    - UPSERT (ON DUPLICATE KEY UPDATE) (since 4.1)
    - Advanced grouping (WITH ROLLUP) (since 4.0.0)
    - FILTER clause (not supported)
    - MERGE statement (not supported, use ON DUPLICATE KEY UPDATE or REPLACE)
    """

    #: The composition skeleton is a catch-all: the switches written here
    #: (upsert/on-conflict spelling, JSON arrows, ALTER index actions, ...) are
    #: leftovers of the mixin split, not one capability question.
    __capability_kind__ = "container"

    def __init__(self, version: Optional[Tuple[int, int, int]] = None,
                 sql_mode: Optional[str] = None):
        """
        Initialize MySQL dialect with specific version.

        Args:
            version: MySQL version tuple (major, minor, patch).
                If None, the dialect must be adapted via
                backend.introspect_and_adapt() before version-dependent
                features can be used.
            sql_mode: MySQL SQL mode string (e.g. "STRICT_TRANS_TABLES" or
                "...NO_BACKSLASH_ESCAPES"). Controls whether string literal
                escaping must double backslashes.
        """
        super().__init__()
        self._reserved_words = MYSQL_RESERVED_WORDS
        if version is not None:
            self.version = version
        self.sql_mode = sql_mode or "STRICT_TRANS_TABLES"

    @property
    def no_backslash_escapes(self) -> bool:
        """Whether ``NO_BACKSLASH_ESCAPES`` is in the active SQL mode.

        When active, backslash is a literal character (not an escape), so
        string literals must NOT double backslashes; only single quotes need
        doubling.
        """
        return "NO_BACKSLASH_ESCAPES" in self.sql_mode.upper()

    def get_parameter_placeholder(self, position: int = 0) -> str:
        """MySQL uses '%s' for placeholders."""
        return "%s"

    def get_server_version(self) -> Tuple[int, int, int]:
        """Return the MySQL version this dialect is configured for."""
        return self.version

    def supports_drop_column(self) -> bool:
        """MySQL supports ``ALTER TABLE ... DROP COLUMN`` on every version."""
        return True

    def supports_alter_table_index_actions(self) -> bool:
        """MySQL supports ``ALTER TABLE ... ADD/DROP INDEX`` on every version."""
        return True

    def supports_transactional_ddl(self) -> bool:
        """MySQL commits each DDL statement implicitly."""
        return False

    def validate_transactional_ddl_gate(self, expr: object) -> bool:
        """One check: DDL participates in the enclosing transaction. Returns True or raises."""
        if not self.supports_transactional_ddl():
            raise UnsupportedFeatureError(
                self.name,
                "transactional DDL",
                suggestion=(
                    "MySQL commits each DDL statement implicitly, so a DDL "
                    "change cannot be rolled back with the surrounding transaction."
                ),
            )
        return True

    def validate_database_assigned_integer_column_gate(self, expr: object) -> bool:
        """One check: an integer column's value may come from the database."""
        if not self.supports_database_assigned_integer_column():
            raise UnsupportedFeatureError(
                self.name,
                "database-assigned integer columns",
            )
        return True

    #: Server and session parameters recorded during adaptation.
    #:
    #: They are not capabilities: an operator can change them, so no version
    #: decides them. ``introspect_and_adapt`` reads them from the live session
    #: and records the answers here.
    _server_parameters: Dict[str, Any] = {}

    def set_server_parameters(self, values: Dict[str, Any]) -> None:
        """Record what the live server reported about itself."""
        self._server_parameters = dict(values)

    def server_parameters(self) -> Dict[str, Any]:
        """Every parameter value recorded, keyed by its MySQL name."""
        return dict(self._server_parameters)

    def explicit_defaults_for_timestamp(self) -> bool:
        """Whether TIMESTAMP columns hold only what a statement wrote.

        The session's recorded value wins (MySQL reports ``ON`` / ``OFF``). When
        no session was read, this answers the server's **measured default**:
        implicit before 8.0.2, explicit from 8.0.2 on -- measured on 5.6.51,
        5.7.44 and 8.4.13, each with its factory settings.
        """
        recorded = self._server_parameters.get("explicit_defaults_for_timestamp")
        if recorded is not None:
            return self._flag(recorded)
        return self.version_at_least((8, 0, 2))

    def auto_increment_increment(self) -> Optional[int]:
        """The session's ``auto_increment_increment``, or ``None`` when unread.

        A generated key advances by this step, so a batch's keys follow from the
        one ``LAST_INSERT_ID`` reports only when the step is known. Like the
        other session parameters it is recorded by ``introspect_and_adapt``;
        a session that never answered leaves it unknown, and an unknown step
        is never assumed to be 1.
        """
        recorded = self._server_parameters.get("auto_increment_increment")
        if recorded is None:
            return None
        try:
            step = int(str(recorded).strip())
        except (TypeError, ValueError):
            return None
        return step if step >= 1 else None

    def sql_mode(self) -> Optional[str]:
        """The session's ``sql_mode``, as MySQL spells it."""
        return self._server_parameters.get("sql_mode")

    @staticmethod
    def _flag(value: Any) -> bool:
        """Read MySQL's boolean spelling: ``ON`` / ``1`` are true."""
        return str(value).strip().upper() in ("ON", "1", "TRUE")

    def create_schema_differ(self):
        """Return the MySQL schema differ (ordinal-position aware)."""
        from rhosocial.activerecord.backend.impl.mysql.schema.differ import (
            MySQLSchemaDiffer,
        )

        return MySQLSchemaDiffer()

    def escape_sql_string(self, value: str) -> str:
        """Escape string for MySQL with backslash support.

        MySQL default SQL mode (STRICT_TRANS_TABLES) treats backslash as an
        escape character, so backslashes are doubled. Under
        ``NO_BACKSLASH_ESCAPES`` backslash is a literal character and must
        NOT be doubled (only single quotes are doubled). Single quotes are
        always escaped by doubling regardless of SQL mode.

        Args:
            value: The string value to escape

        Returns:
            Escaped string safe for use in MySQL SQL statements
        """
        if not self.no_backslash_escapes:
            value = value.replace("\\", "\\\\")
        value = value.replace("'", "''")
        return value

    def _escape_identifier_atom(self, identifier: str) -> str:
        """Double backticks in a declared identifier atom before quoting."""
        return identifier.replace("`", "``")

    def format_identifier(self, identifier: str, need_quote: bool = True) -> str:
        """
        Format identifier using MySQL's backtick quoting mechanism.

        Args:
            identifier: Raw identifier string
            need_quote: Whether to quote the identifier. Default True.
                When False, the identifier is returned as-is without escaping.

        Returns:
            Quoted identifier with escaped internal backticks
        """
        if not need_quote:
            if self.is_reserved_word(identifier):
                import warnings
                from rhosocial.activerecord.backend.warnings import IdentifierQuotingWarning
                warnings.warn(
                    f"Identifier '{identifier}' is a reserved word in {self.name} "
                    f"and may cause SQL errors without quoting.",
                    IdentifierQuotingWarning,
                    stacklevel=2,
                )
            return identifier
        # Escape any internal backticks by doubling them
        escaped = self._escape_identifier_atom(identifier)
        return f"`{escaped}`"

    def supports_json_arrow_operators(self) -> bool:
        """Check if MySQL version supports -> and ->> operators."""
        return self.version_at_least((5, 7, 9))

    def supports_upsert(self) -> bool:
        """Whether UPSERT (ON DUPLICATE KEY UPDATE) is supported."""
        return True  # Supported since MySQL 4.1

    def supports_on_conflict_clause(self) -> bool:
        """Whether INSERT can carry an ON CONFLICT style clause.

        MySQL expresses upsert via ON DUPLICATE KEY UPDATE.
        """
        return True

    def supports_on_conflict_target(self) -> bool:
        """False: ON DUPLICATE KEY fires on any unique violation.

        The clause cannot name the uniqueness the caller means, so a named
        target cannot be honoured.
        """
        return False

    def supports_on_conflict_do_nothing(self) -> bool:
        """False: MySQL has no DO NOTHING form.

        ``INSERT IGNORE`` is a different statement and is not equivalent: it
        also downgrades unrelated errors to warnings.
        """
        return False

    def supports_on_conflict_do_update(self) -> bool:
        return True

    def supports_on_conflict_update_where(self) -> bool:
        """False: ON DUPLICATE KEY UPDATE has no WHERE clause."""
        return False

    def supports_multiple_on_conflict_clauses(self) -> bool:
        """MySQL's ON DUPLICATE KEY UPDATE allows only a single clause."""
        return False

    def format_insert_statement(self, expr: "InsertStatement") -> Tuple[str, tuple]:
        """Format INSERT statement with MySQL-specific options.

        Extends the base implementation to support the typed flags on
        ``MySQLInsertExpression``:
        - ``ignore=True`` 鈫?``INSERT IGNORE``
        - ``replace=True`` 鈫?``REPLACE INTO``

        The flags are this backend's own derived-node contract, so they are
        read off ``MySQLInsertExpression`` by type; a plain core
        ``InsertStatement`` spells neither and formats a plain ``INSERT``.
        Their mutual-exclusion rules are enforced by the derived node's
        constructor, not here.

        Args:
            expr: InsertStatement instance

        Returns:
            Tuple of (SQL string, parameters tuple)

        Raises:
            TypeError: If ``expr.into`` is not a Table. Checked here rather than
                in the constructor because the dialect is known at format time
                and not necessarily at construction time, and a View or a
                Sequence in the INTO slot formats through its own formatter --
                a well-formed INSERT writing to something the caller never
                named.
        """
        # Perform strict parameter validation
        if self.strict_validation:
            expr.validate(strict=True)

        require_kind(expr.into, Table, "InsertStatement.into")

        is_replace = is_ignore = False
        from .expression.statements.dml import MySQLInsertExpression

        if isinstance(expr, MySQLInsertExpression):
            is_replace = expr.replace
            is_ignore = expr.ignore

        all_params: List[Any] = []
        table_sql, table_params = expr.into.to_sql()
        all_params.extend(table_params)
        if expr.partition is not None:
            partition_sql, partition_params = self.format_insert_partition_selection(
                expr.partition
            )
            table_sql = f"{table_sql} {partition_sql}"
            all_params.extend(partition_params)

        # Format INSERT or REPLACE clause
        if is_replace:
            parts = ["REPLACE INTO"]
        else:
            parts = ["INSERT"]
            if is_ignore:
                parts.append("IGNORE")
            parts.append("INTO")
        parts.append(table_sql)

        columns_sql = ""
        if expr.columns:
            columns_sql = "(" + ", ".join([self.format_identifier(c) for c in expr.columns]) + ")"
            parts.append(columns_sql)

        # Format source (VALUES, SELECT, or DEFAULT VALUES)
        from rhosocial.activerecord.backend.expression.statements import DefaultValuesSource, ValuesSource, SelectSource

        if isinstance(expr.source, DefaultValuesSource):
            parts.append("DEFAULT VALUES")
        elif isinstance(expr.source, ValuesSource):
            # A cell is either an expression or a bare host value, and the
            # base formatter owns that judgement in one place -- the local
            # loop this used to be wrote ``val.to_sql()`` per cell and could
            # not accept a bare value at all.
            values_sql, values_params = self.format_insert_values_source(expr.source)
            parts.append(values_sql)
            all_params.extend(values_params)
        elif isinstance(expr.source, SelectSource):
            s_sql, s_params = expr.source.select_query.to_sql()
            parts.append(s_sql)
            all_params.extend(s_params)

        sql = " ".join(parts)

        # Handle ON CONFLICT (ON DUPLICATE KEY UPDATE for MySQL)
        if expr.on_conflict:
            conflict_sql, conflict_params = self.format_on_conflict_clauses(expr)
            sql += f" {conflict_sql}"
            all_params.extend(conflict_params)

        # Note: MySQL does not support RETURNING clause
        if expr.returning:
            from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

            raise UnsupportedFeatureError(self.name, "RETURNING clause (MySQL does not support RETURNING)")

        return sql, tuple(all_params)

