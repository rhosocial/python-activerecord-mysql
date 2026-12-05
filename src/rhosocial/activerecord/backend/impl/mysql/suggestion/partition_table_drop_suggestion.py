# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_table_drop_suggestion.py
"""MySQL's partition table-drop suggestion.

Suggests dropping the whole partitioned table with a real ``DropTableStatement``
rather than an inline ``REMOVE PARTITIONING``. A request naming no table answers
explicit ``False``.
"""

from __future__ import annotations

from ....expression import DropTableStatement
from ....suggestion import PartitionRequest, PartitionTableDropSuggestion
from ....suggestion.definitions import PartitionProperty
from ....suggestion.definitions import partition_property_reports
from ._common import MySQLPartitionSuggestionBase

__all__ = ["MySQLPartitionTableDropSuggestionMixin"]


class MySQLPartitionTableDropSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest dropping the whole partitioned table."""

    def suggest_partition_table_drop(
        self, request: PartitionRequest
    ) -> PartitionTableDropSuggestion:
        """Suggest dropping the whole partitioned table (not REMOVE PARTITIONING)."""
        table = self._suggestion_table(request)
        if table is None:
            reason = "no target table was named in the plan"
            return PartitionTableDropSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested, (), {PartitionProperty.TABLE: reason}
                ),
            )
        return PartitionTableDropSuggestion(
            (DropTableStatement(self, table),),
            property_reports=partition_property_reports(
                request.requested, (PartitionProperty.TABLE,)
            ),
        )