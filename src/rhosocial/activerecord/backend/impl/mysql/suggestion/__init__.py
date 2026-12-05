# src/rhosocial/activerecord/backend/impl/mysql/suggestion/__init__.py
"""Backend-owned DDL suggestion implementations for MySQL.

A suggestion is not an expression: the data classes and renderers live in core
``rhosocial.activerecord.backend.suggestion``. Only the per-backend answers
belong here, kept out of ``mixins`` so the two concerns stay separate.

There is one module per partition-lifecycle point, mirroring the SQLite
suggestion package. Shared plan-reading helpers and their common base live in
``_common.py``; the four migration change points read their frozen projections
through ``_change_projection.py``.
"""

from ._common import MySQLPartitionSuggestionBase
from .batch_limits_suggestion import MySQLBatchLimitsSuggestionMixin
from .column_reorder_suggestion import MySQLColumnReorderSuggestionMixin
from .column_type_suggestion import MySQLColumnTypeSuggestionMixin
from .data_adapter_suggestion import MySQLDataAdapterSuggestionMixin
from .data_type_suggestion import MySQLDataTypeSuggestionMixin
from .data_type_suggestions import MySQLDataTypeSuggestionsMixin
from .dml_returning_suggestion import MySQLDMLReturningSuggestionMixin
from .explain_format_suggestion import MySQLExplainFormatSuggestionMixin
from .function_suggestion import MySQLFunctionSuggestionMixin
from .index_suggestion import MySQLIndexTypeSuggestionMixin
from .general_suggestions import (
    MySQLCreateTableLayoutSuggestionMixin,
    MySQLStringConcatenationSuggestionMixin,
)
from .generated_key_suggestion import MySQLGeneratedKeySuggestionMixin
from .partition_add_suggestion import MySQLPartitionAddSuggestionMixin
from .partition_build_suggestion import MySQLPartitionBuildSuggestionMixin
from .partition_drop_suggestion import MySQLPartitionDropSuggestionMixin
from .partition_merge_suggestion import MySQLPartitionMergeSuggestionMixin
from .partition_retention_suggestion import MySQLPartitionRetentionSuggestionMixin
from .partition_scheme_change_suggestion import MySQLPartitionSchemeChangeSuggestionMixin
from .partition_split_suggestion import MySQLPartitionSplitSuggestionMixin
from .partition_table_alter_suggestion import MySQLPartitionTableAlterSuggestionMixin
from .partition_table_drop_suggestion import MySQLPartitionTableDropSuggestionMixin
from .specific_column_type_suggestion import MySQLSpecificColumnTypeSuggestionMixin
from .specific_data_adapter_suggestion import (
    MySQLSpecificDataAdapterSuggestionMixin,
)
from .specific_data_type_suggestion import MySQLSpecificDataTypeSuggestionMixin
from .substitute_type_suggestion import MySQLSubstituteTypeSuggestionMixin
from .table_constraint_change_suggestion import MySQLTableConstraintChangeSuggestionMixin
from .table_index_change_suggestion import MySQLTableIndexChangeSuggestionMixin
from .table_options_suggestion import (
    MySQLStorageEngineSuggestionMixin,
    MySQLTextEncodingSuggestionMixin,
)

__all__ = [
    "MySQLPartitionSuggestionBase",
    "MySQLBatchLimitsSuggestionMixin",
    "MySQLColumnReorderSuggestionMixin",
    "MySQLColumnTypeSuggestionMixin",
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
    "MySQLPartitionBuildSuggestionMixin",
    "MySQLPartitionDropSuggestionMixin",
    "MySQLPartitionMergeSuggestionMixin",
    "MySQLPartitionRetentionSuggestionMixin",
    "MySQLPartitionSchemeChangeSuggestionMixin",
    "MySQLPartitionSplitSuggestionMixin",
    "MySQLPartitionTableAlterSuggestionMixin",
    "MySQLPartitionTableDropSuggestionMixin",
    "MySQLSubstituteTypeSuggestionMixin",
    "MySQLTableConstraintChangeSuggestionMixin",
    "MySQLTableIndexChangeSuggestionMixin",
    "MySQLStorageEngineSuggestionMixin",
    "MySQLTextEncodingSuggestionMixin",
]
