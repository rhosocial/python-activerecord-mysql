# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_repair_suggestion.py
"""MySQL's ``repair`` partition suggestion."""

from __future__ import annotations

from ....suggestion import PartitionRepairRequest, PartitionRepairSuggestion
from ..expression.query_parts.partition import MySQLRepairPartitionExpression
from ._common import MySQLPartitionSuggestionBase, _named_partition_suggestion

__all__ = ["MySQLPartitionRepairSuggestionMixin"]


class MySQLPartitionRepairSuggestionMixin(MySQLPartitionSuggestionBase):
    """Repair named partitions."""

    def suggest_partition_repair(
        self, request: PartitionRepairRequest
    ) -> PartitionRepairSuggestion:
        return _named_partition_suggestion(
            self,
            request,
            PartitionRepairSuggestion,
            MySQLRepairPartitionExpression,
            self.supports_repair_partition(),
            "REPAIR",
        )
