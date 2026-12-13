# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_check_suggestion.py
"""MySQL's ``check`` partition suggestion."""

from __future__ import annotations

from ....suggestion import PartitionCheckRequest, PartitionCheckSuggestion
from ..expression.query_parts.partition import MySQLCheckPartitionExpression
from ._common import MySQLPartitionSuggestionBase, _named_partition_suggestion

__all__ = ["MySQLPartitionCheckSuggestionMixin"]


class MySQLPartitionCheckSuggestionMixin(MySQLPartitionSuggestionBase):
    """Check named partitions' data and index consistency."""

    def suggest_partition_check(self, request: PartitionCheckRequest) -> PartitionCheckSuggestion:
        return _named_partition_suggestion(
            self,
            request,
            PartitionCheckSuggestion,
            MySQLCheckPartitionExpression,
            self.supports_check_partition(),
            "CHECK",
        )
