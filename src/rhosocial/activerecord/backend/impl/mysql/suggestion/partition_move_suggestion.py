# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_move_suggestion.py
"""MySQL's ``move`` partition suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionMoveRequest,
    PartitionMoveSuggestion,
    PartitionOperation,
    PartitionProperty,
)
from ._common import MySQLPartitionSuggestionBase, _refused

__all__ = ["MySQLPartitionMoveSuggestionMixin"]


class MySQLPartitionMoveSuggestionMixin(MySQLPartitionSuggestionBase):
    """Offer ``REBUILD PARTITION`` in place of a native move statement."""

    def suggest_partition_move(self, request: PartitionMoveRequest) -> PartitionMoveSuggestion:
        honoured = (PartitionProperty.TABLE,) if self._suggestion_table(request.table) else ()
        return _refused(
            request,
            PartitionMoveSuggestion,
            alternatives=(PartitionOperation.REBUILD,),
            honoured=honoured,
            reasons={
                PartitionProperty.NAMES: "MySQL has no MOVE PARTITION statement",
                PartitionProperty.DESTINATION: "MySQL has no MOVE PARTITION statement",
            },
        )
