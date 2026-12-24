# src/rhosocial/activerecord/backend/impl/mysql/explain/__init__.py
"""MySQL-specific EXPLAIN result types.

``IndexUsage`` is the shared cross-backend index-usage vocabulary defined by
:mod:`rhosocial.activerecord.backend.explain.usage`; it is re-exported here
for callers that import backend-specific EXPLAIN symbols from one module.

The structured ``FORMAT=JSON`` models and their per-schema readers come from
:mod:`.json_plan`; a parsed plan is reachable as
``MySQLExplainResult.json_plan`` once the backend has seen a JSON answer.
"""

from rhosocial.activerecord.backend.explain import IndexUsage

from .json_plan import (
    MySQLExplainJsonCostInfo,
    MySQLExplainJsonLegacyPlanReader,
    MySQLExplainJsonModernPlanReader,
    MySQLExplainJsonPlan,
    MySQLExplainJsonTableAccess,
)
from .types import MySQLExplainResult, MySQLExplainPlanFormat, MySQLExplainRow

__all__ = [
    "IndexUsage",
    "MySQLExplainJsonCostInfo",
    "MySQLExplainJsonLegacyPlanReader",
    "MySQLExplainJsonModernPlanReader",
    "MySQLExplainJsonPlan",
    "MySQLExplainJsonTableAccess",
    "MySQLExplainPlanFormat",
    "MySQLExplainResult",
    "MySQLExplainRow",
]
