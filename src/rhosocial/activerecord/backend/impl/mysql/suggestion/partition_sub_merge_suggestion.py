# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_sub_merge_suggestion.py
"""MySQL's subpartition-merge suggestion, carried by REORGANIZE PARTITION."""

from __future__ import annotations

from ....suggestion import (
    PartitionProperty,
    PartitionSubMergeRequest,
    PartitionSubMergeSuggestion,
)
from ..expression.query_parts.partition import MySQLReorganizePartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionSubMergeSuggestionMixin"]


class MySQLPartitionSubMergeSuggestionMixin(MySQLPartitionSuggestionBase):
    """Merge parent definitions carrying their consolidated subpartitions."""

    def suggest_partition_sub_merge(self, request: PartitionSubMergeRequest) -> PartitionSubMergeSuggestion:
        table = self._suggestion_table(request.table)
        if table is None:
            return _refused(
                request,
                PartitionSubMergeSuggestion,
                reasons={PartitionProperty.TABLE: "no target table was named"},
            )
        if _word(request.strategy) not in _RANGE | _LIST or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            return _refused(
                request,
                PartitionSubMergeSuggestion,
                honoured=(PartitionProperty.TABLE,),
                reasons={
                    PartitionProperty.NAMES: "MySQL subpartitions require RANGE/LIST parents",
                    PartitionProperty.TARGET: "MySQL subpartitions require RANGE/LIST parents",
                },
            )
        names = self._partition_names(request)
        into = self._suggestion_definitions(request.target)
        if not names or len(names) < 2 or not into:
            honoured = [PartitionProperty.TABLE]
            reasons = {}
            if names and len(names) >= 2:
                honoured.append(PartitionProperty.NAMES)
            else:
                reasons[PartitionProperty.NAMES] = "at least two source partitions must be named"
            if into:
                honoured.append(PartitionProperty.TARGET)
            else:
                reasons[PartitionProperty.TARGET] = "no merged definition was supplied"
            return _refused(
                request,
                PartitionSubMergeSuggestion,
                honoured=honoured,
                reasons=reasons,
            )
        if not self.supports_subpartitioning() or not self.supports_reorganize_partition():
            reason = "this server cannot reorganize subpartitioned partitions"
            return _refused(
                request,
                PartitionSubMergeSuggestion,
                honoured=(
                    PartitionProperty.TABLE,
                    PartitionProperty.NAMES,
                    PartitionProperty.TARGET,
                ),
                reasons={
                    PartitionProperty.NAMES: reason,
                    PartitionProperty.TARGET: reason,
                },
            )
        operation = MySQLReorganizePartitionExpression(self, table, names, into)
        return _valued(
            request,
            PartitionSubMergeSuggestion,
            (operation,),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.NAMES,
                PartitionProperty.TARGET,
            ),
        )
