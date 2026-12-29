# src/rhosocial/activerecord/backend/impl/mysql/suggestion/__init__.py
"""Backend-owned DDL suggestion implementations for MySQL.

Each supported partition operation has its own module, protocol method and core
value class. Operations MySQL cannot address are structurally absent rather than
being hidden behind a family dispatcher. Shared plan-reading helpers live in
``_common.py``; migration change points remain separate suggestion protocols.
"""

from ._common import MySQLPartitionSuggestionBase
from .batch_limits_suggestion import MySQLBatchLimitsSuggestionMixin
from .column_reorder_suggestion import MySQLColumnReorderSuggestionMixin
from .column_type_suggestion import MySQLColumnTypeSuggestionMixin
from .create_table_suggestion import MySQLCreateTableSuggestionMixin
from .drop_table_suggestion import MySQLDropTableSuggestionMixin
from .alter_table_suggestion import MySQLAlterTableSuggestionMixin
from .data_adapter_suggestion import MySQLDataAdapterSuggestionMixin
from .data_type_suggestion import MySQLDataTypeSuggestionMixin
from .data_type_suggestions import MySQLDataTypeSuggestionsMixin
from .dml_returning_suggestion import MySQLDMLReturningSuggestionMixin
from .explain_format_suggestion import MySQLExplainFormatSuggestionMixin
from .function_suggestion import MySQLFunctionSuggestionMixin
from .general_suggestions import (
    MySQLCreateTableLayoutSuggestionMixin,
    MySQLStringConcatenationSuggestionMixin,
)
from .generated_key_suggestion import MySQLGeneratedKeySuggestionMixin
from .index_suggestion import MySQLIndexTypeSuggestionMixin
from .partition_add_suggestion import MySQLPartitionAddSuggestionMixin
from .partition_analyze_suggestion import MySQLPartitionAnalyzeSuggestionMixin
from .partition_attach_suggestion import MySQLPartitionAttachSuggestionMixin
from .partition_build_suggestion import MySQLPartitionBuildSuggestionMixin
from .partition_check_suggestion import MySQLPartitionCheckSuggestionMixin
from .partition_coalesce_suggestion import MySQLPartitionCoalesceSuggestionMixin
from .partition_detach_suggestion import MySQLPartitionDetachSuggestionMixin
from .partition_drop_suggestion import MySQLPartitionDropSuggestionMixin
from .partition_exchange_suggestion import MySQLPartitionExchangeSuggestionMixin
from .partition_move_suggestion import MySQLPartitionMoveSuggestionMixin
from .partition_optimize_suggestion import MySQLPartitionOptimizeSuggestionMixin
from .partition_rebuild_suggestion import MySQLPartitionRebuildSuggestionMixin
from .partition_remove_partitioning_suggestion import (
    MySQLPartitionRemovePartitioningSuggestionMixin,
)
from .partition_repair_suggestion import MySQLPartitionRepairSuggestionMixin
from .partition_retention_suggestion import MySQLPartitionRetentionSuggestionMixin
from .partition_scheme_change_suggestion import MySQLPartitionSchemeChangeSuggestionMixin
from .partition_split_suggestion import MySQLPartitionSplitSuggestionMixin
from .partition_sub_merge_suggestion import MySQLPartitionSubMergeSuggestionMixin
from .partition_sub_split_suggestion import MySQLPartitionSubSplitSuggestionMixin
from .partition_table_drop_suggestion import MySQLPartitionTableDropSuggestionMixin
from .partition_truncate_suggestion import MySQLPartitionTruncateSuggestionMixin
from .specific_column_type_suggestion import MySQLSpecificColumnTypeSuggestionMixin
from .specific_data_adapter_suggestion import MySQLSpecificDataAdapterSuggestionMixin
from .specific_data_type_suggestion import MySQLSpecificDataTypeSuggestionMixin
from .substitute_type_suggestion import MySQLSubstituteTypeSuggestionMixin
from .table_constraint_change_suggestion import MySQLTableConstraintChangeSuggestionMixin
from .table_index_change_suggestion import MySQLTableIndexChangeSuggestionMixin
from .table_reshape_suggestion import MySQLTableReshapeSuggestionMixin
from .table_options_suggestion import (
    MySQLStorageEngineSuggestionMixin,
    MySQLTextEncodingSuggestionMixin,
)
from .upsert_suggestion import MySQLUpsertSuggestionMixin

__all__ = [
    "MySQLPartitionSuggestionBase",
    "MySQLBatchLimitsSuggestionMixin",
    "MySQLColumnReorderSuggestionMixin",
    "MySQLColumnTypeSuggestionMixin",
    "MySQLCreateTableSuggestionMixin",
    "MySQLDropTableSuggestionMixin",
    "MySQLAlterTableSuggestionMixin",
    "MySQLDataAdapterSuggestionMixin",
    "MySQLDataTypeSuggestionMixin",
    "MySQLDataTypeSuggestionsMixin",
    "MySQLDMLReturningSuggestionMixin",
    "MySQLExplainFormatSuggestionMixin",
    "MySQLIndexTypeSuggestionMixin",
    "MySQLSpecificColumnTypeSuggestionMixin",
    "MySQLSpecificDataAdapterSuggestionMixin",
    "MySQLSpecificDataTypeSuggestionMixin",
    "MySQLFunctionSuggestionMixin",
    "MySQLCreateTableLayoutSuggestionMixin",
    "MySQLStringConcatenationSuggestionMixin",
    "MySQLGeneratedKeySuggestionMixin",
    "MySQLPartitionAddSuggestionMixin",
    "MySQLPartitionAnalyzeSuggestionMixin",
    "MySQLPartitionAttachSuggestionMixin",
    "MySQLPartitionBuildSuggestionMixin",
    "MySQLPartitionCheckSuggestionMixin",
    "MySQLPartitionCoalesceSuggestionMixin",
    "MySQLPartitionDetachSuggestionMixin",
    "MySQLPartitionDropSuggestionMixin",
    "MySQLPartitionExchangeSuggestionMixin",
    "MySQLPartitionMoveSuggestionMixin",
    "MySQLPartitionOptimizeSuggestionMixin",
    "MySQLPartitionRebuildSuggestionMixin",
    "MySQLPartitionRemovePartitioningSuggestionMixin",
    "MySQLPartitionRepairSuggestionMixin",
    "MySQLPartitionRetentionSuggestionMixin",
    "MySQLPartitionSchemeChangeSuggestionMixin",
    "MySQLPartitionSplitSuggestionMixin",
    "MySQLPartitionSubMergeSuggestionMixin",
    "MySQLPartitionSubSplitSuggestionMixin",
    "MySQLPartitionTableDropSuggestionMixin",
    "MySQLPartitionTruncateSuggestionMixin",
    "MySQLSubstituteTypeSuggestionMixin",
    "MySQLTableConstraintChangeSuggestionMixin",
    "MySQLTableIndexChangeSuggestionMixin",
    "MySQLTableReshapeSuggestionMixin",
    "MySQLStorageEngineSuggestionMixin",
    "MySQLTextEncodingSuggestionMixin",
    "MySQLUpsertSuggestionMixin",
]
