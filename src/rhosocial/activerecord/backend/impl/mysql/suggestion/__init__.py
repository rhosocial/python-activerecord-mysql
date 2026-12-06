# src/rhosocial/activerecord/backend/impl/mysql/suggestion/__init__.py
"""Backend-owned DDL suggestion implementations for MySQL.

A suggestion is not an expression: the data classes and renderers live in core
``rhosocial.activerecord.backend.suggestion``. Only the per-backend answers
belong here, kept out of ``mixins`` so the two concerns stay separate.

There is one module per partition-lifecycle point, mirroring the SQLite
suggestion package -- and the lifecycle points themselves now form one
partition-maintenance family in ``partition_maintenance_suggestion.py``, so one
method answers every operation instead of eight mixins. Shared plan-reading
helpers and their common base live in ``_common.py``; the four migration change
points read their frozen projections through ``_change_projection.py``.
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
from .partition_maintenance_suggestion import (
    MySQLPartitionMaintenanceSuggestionMixin,
)
from .partition_scheme_change_suggestion import MySQLPartitionSchemeChangeSuggestionMixin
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
    "MySQLPartitionMaintenanceSuggestionMixin",
    "MySQLPartitionSchemeChangeSuggestionMixin",
    "MySQLSubstituteTypeSuggestionMixin",
    "MySQLTableConstraintChangeSuggestionMixin",
    "MySQLTableIndexChangeSuggestionMixin",
    "MySQLStorageEngineSuggestionMixin",
    "MySQLTextEncodingSuggestionMixin",
]
