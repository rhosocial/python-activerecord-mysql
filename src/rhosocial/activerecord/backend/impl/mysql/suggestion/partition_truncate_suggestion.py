# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_truncate_suggestion.py
"""MySQL's partition truncate suggestion.

Suggests ``ALTER TABLE ... TRUNCATE PARTITION`` for the named partitions of a
RANGE/LIST table. One operation, one protocol, one method.
"""

from ....suggestion import (
    PartitionOperation,
    PartitionProperty,
    PartitionTruncateRequest,
    PartitionTruncateSuggestion,
)
from ..expression.query_parts.partition import MySQLTruncatePartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _no_action,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionTruncateSuggestionMixin"]


class MySQLPartitionTruncateSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest ``ALTER TABLE ... TRUNCATE PARTITION`` for named partitions."""

    def suggest_partition_truncate(self, request: PartitionTruncateRequest) -> PartitionTruncateSuggestion:
        """Suggest ``ALTER TABLE ... TRUNCATE PARTITION`` for named partitions."""
        word = _word(request.strategy)
        table = self._suggestion_table(request.table)
        honoured = []
        if table is not None:
            honoured.append(PartitionProperty.TABLE)
        reasons = {
            PartitionProperty.TABLE: "no target table was supplied",
            PartitionProperty.NAMES: "no partitions to truncate were named",
        }
        if word not in (_RANGE | _LIST) or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            reason = (
                f"{word} partitions have no per-partition TRUNCATE; "
                "drop and re-add the partition to empty it"
            )
            return _refused(
                request,
                PartitionTruncateSuggestion,
                alternatives=(PartitionOperation.REBUILD,),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        if table is None:
            return _refused(
                request,
                PartitionTruncateSuggestion,
                alternatives=(PartitionOperation.ADD,),
                honoured=honoured,
                reasons=reasons,
            )
        names = self._partition_names(request)
        if names is None:
            return _no_action(
                request,
                PartitionTruncateSuggestion,
                honoured=honoured,
                reasons={PartitionProperty.NAMES: "no partition names were supplied"},
            )
        if not self.supports_truncate_partition():
            reason = "this server does not support TRUNCATE PARTITION"
            return _refused(
                request,
                PartitionTruncateSuggestion,
                alternatives=(PartitionOperation.REBUILD,),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        honoured.append(PartitionProperty.NAMES)
        return _valued(
            request,
            PartitionTruncateSuggestion,
            (MySQLTruncatePartitionExpression(self, table, names),),
            honoured=tuple(honoured),
        )
