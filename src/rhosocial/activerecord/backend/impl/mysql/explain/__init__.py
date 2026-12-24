# src/rhosocial/activerecord/backend/impl/mysql/explain/__init__.py
"""MySQL-specific EXPLAIN result types.

``IndexUsage`` is the shared cross-backend index-usage vocabulary defined by
:mod:`rhosocial.activerecord.backend.explain.usage`; it is re-exported here
for callers that import backend-specific EXPLAIN symbols from one module.
"""

from rhosocial.activerecord.backend.explain import IndexUsage

from .types import MySQLExplainResult, MySQLExplainRow

__all__ = [
    "IndexUsage",
    "MySQLExplainResult",
    "MySQLExplainRow",
]
