# src/rhosocial/activerecord/backend/impl/mysql/mixins/__init__.py
from .introspection import MySQLIntrospectionMixin
from .transaction import MySQLTransactionMixin
from .backend_mixin import MySQLBackendMixin
from .trigger import MySQLTriggerMixin
from .partition import MySQLPartitionMixin
from .partition_maintenance import MySQLPartitionMaintenanceMixin
from .partition_selection import MySQLPartitionSelectionMixin
from .ddl_table import MySQLTableMixin
from .ddl_alter_table_options import MySQLAlterTableOptionsMixin
from .set_type import MySQLSetTypeMixin
from .json import MySQLJSONFunctionMixin
from .spatial import MySQLSpatialMixin
from .vector import MySQLVectorMixin
from .dml import MySQLDMLOperationMixin
from .fulltext import MySQLFullTextSearchMixin
from .locking import MySQLLockingMixin
from .column import MySQLModifyColumnMixin
from .concurrency import MySQLConcurrencyMixin, AsyncMySQLConcurrencyMixin
from .json_duality_view import MySQLJsonDualityViewMixin
from .index import MySQLIndexMixin
from .index_hint import MySQLIndexHintMixin
from .optimizer_hint import MySQLOptimizerHintMixin
from .types import MySQLTypeSupportMixin
from .ddl_rename_table import MySQLRenameTableMixin
from .truncate import MySQLTruncateMixin
from .ddl_table_statement import MySQLTableStatementMixin
from .maintenance import MySQLMaintenanceMixin
from .routine import MySQLRoutineMixin
from .load_xml import MySQLLoadXMLLMixin
from .admin import MySQLAdminCommandMixin
from .datetime import MySQLDateTimeMixin
from .charset_collation import (
    MySQLCharset,
    MySQLCollation,
    MySQLStorageEngine,
    MySQLCharsetCollationMixin,
)
from .cte import MySQLCTEMixin
from .window import MySQLWindowMixin
from .grouping import MySQLGroupingMixin
from .explain import MySQLExplainMixin
from .dql import MySQLDQLMixin
from .join import MySQLJoinMixin
from .set_operation import MySQLSetOperationMixin
from .ddl_column import MySQLDDLColumnMixin
from .ddl_alter_modifiers import MySQLAlterTableModifierMixin
from .ddl_alter_table_actions import MySQLAlterTableActionsMixin
from .ddl_view import MySQLViewMixin
from .schema import MySQLSchemaMixin
from .ddl_database import MySQLDatabaseMixin
from .constraint import MySQLConstraintMixin
from .generated_column import MySQLGeneratedColumnMixin
from .function import MySQLFunctionMixin
from .namespace import MySQLNamespaceMixin
from .column_type import MySQLColumnTypeMixin
from .literal import MySQLLiteralValueMixin

# ``__all__`` is the mixin surface: the names ``dialect.py`` mixes into
# MySQLDialect. ``require_kind`` from ``.object_kind`` is deliberately absent --
# it is a helper the formatters call, not a mixin -- and it is imported
# explicitly by the modules that use it, which is what every other name here
# does too.
__all__ = [
    "MySQLIntrospectionMixin",
    "MySQLTransactionMixin",
    "MySQLBackendMixin",
    "MySQLTriggerMixin",
    "MySQLPartitionMixin",
    "MySQLPartitionMaintenanceMixin",
    "MySQLPartitionSelectionMixin",
    "MySQLTableMixin",
    "MySQLAlterTableOptionsMixin",
    "MySQLAlterTableActionsMixin",
    "MySQLSetTypeMixin",
    "MySQLJSONFunctionMixin",
    "MySQLSpatialMixin",
    "MySQLVectorMixin",
    "MySQLDMLOperationMixin",
    "MySQLFullTextSearchMixin",
    "MySQLLockingMixin",
    "MySQLModifyColumnMixin",
    "MySQLConcurrencyMixin",
    "AsyncMySQLConcurrencyMixin",
    "MySQLJsonDualityViewMixin",
    "MySQLIndexMixin",
    "MySQLIndexHintMixin",
    "MySQLOptimizerHintMixin",
    "MySQLTypeSupportMixin",
    "MySQLRenameTableMixin",
    "MySQLTruncateMixin",
    "MySQLTableStatementMixin",
    "MySQLMaintenanceMixin",
    "MySQLRoutineMixin",
    "MySQLLoadXMLLMixin",
    "MySQLAdminCommandMixin",
    "MySQLDateTimeMixin",
    "MySQLCharset",
    "MySQLCollation",
    "MySQLStorageEngine",
    "MySQLCharsetCollationMixin",
    "MySQLCTEMixin",
    "MySQLWindowMixin",
    "MySQLGroupingMixin",
    "MySQLExplainMixin",
    "MySQLDQLMixin",
    "MySQLJoinMixin",
    "MySQLSetOperationMixin",
    "MySQLDDLColumnMixin",
    "MySQLAlterTableModifierMixin",
    "MySQLViewMixin",
    "MySQLSchemaMixin",
    "MySQLDatabaseMixin",
    "MySQLConstraintMixin",
    "MySQLGeneratedColumnMixin",
    "MySQLFunctionMixin",
    "MySQLNamespaceMixin",
    "MySQLColumnTypeMixin",
    "MySQLLiteralValueMixin",
]

