# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_drop_suggestion.py
"""MySQL's partition drop suggestion.

Suggests ``ALTER TABLE ... DROP PARTITION`` for the named partitions of a
RANGE/LIST table. HASH/KEY shrink via COALESCE PARTITION (coalesce operation),
so they answer explicit refusal. One operation, one protocol, one method.
"""

from ....suggestion import (
    PartitionDropRequest,
    PartitionDropSuggestion,
    PartitionOperation,
    PartitionProperty,
)
from ..expression.query_parts.partition import MySQLDropPartitionExpression
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _no_action,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionDropSuggestionMixin"]


class MySQLPartitionDropSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest ``ALTER TABLE ... DROP PARTITION`` for named RANGE/LIST partitions."""

    def suggest_partition_drop(self, request: PartitionDropRequest) -> PartitionDropSuggestion:
        """Suggest ``ALTER TABLE ... DROP PARTITION`` for named partitions."""
        word = _word(request.strategy)
        table = self._suggestion_table(request.table)
        honoured = []
        if table is not None:
            honoured.append(PartitionProperty.TABLE)
        reasons = {
            PartitionProperty.TABLE: "no target table was supplied",
            PartitionProperty.NAMES: "no partitions to drop were named",
        }
        if word not in (_RANGE | _LIST) or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            reason = (
                f"{word} partitions shrink via COALESCE PARTITION "
                "(the coalesce operation), not DROP PARTITION"
            )
            return _refused(
                request,
                PartitionDropSuggestion,
                alternatives=(PartitionOperation.COALESCE,),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        if table is None:
            return _refused(
                request,
                PartitionDropSuggestion,
                alternatives=(PartitionOperation.ADD,),
                honoured=honoured,
                reasons=reasons,
            )
        names = self._partition_names(request)
        if names is None:
            return _no_action(
                request,
                PartitionDropSuggestion,
                honoured=honoured,
                reasons={PartitionProperty.NAMES: "no partition names were supplied"},
            )
        if not self.supports_drop_partition():
            reason = "this server does not support DROP PARTITION"
            return _refused(
                request,
                PartitionDropSuggestion,
                alternatives=(PartitionOperation.REBUILD,),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        honoured.append(PartitionProperty.NAMES)
        return _valued(
            request,
            PartitionDropSuggestion,
            (MySQLDropPartitionExpression(self, table, names),),
            honoured=tuple(honoured),
        )
