# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_detach_suggestion.py
"""MySQL's partition detach suggestion.

MySQL has no DETACH PARTITION statement: the intent is spelled by exchanging
the partition into a plain table, then dropping the partition. One operation,
one protocol, one method.
"""

from ....suggestion import (
    PartitionDetachRequest,
    PartitionDetachSuggestion,
    PartitionOperation,
    PartitionProperty,
)
from ..expression.query_parts.partition import (
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
)
from ._common import (
    _LIST,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _no_action,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionDetachSuggestionMixin"]


class MySQLPartitionDetachSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest EXCHANGE + DROP PARTITION to detach a partition."""

    def suggest_partition_detach(self, request: PartitionDetachRequest) -> PartitionDetachSuggestion:
        """Suggest the EXCHANGE-then-DROP chain for a partition detach."""
        word = _word(request.strategy)
        table = self._suggestion_table(request.table)
        target = self._suggestion_table(self._one_target(request.target))
        honoured = []
        if table is not None:
            honoured.append(PartitionProperty.TABLE)
        reasons = {
            PartitionProperty.TABLE: "no target table was supplied",
            PartitionProperty.NAMES: "no partition names were supplied",
            PartitionProperty.TARGET: "no target table was supplied",
        }
        if word not in (_RANGE | _LIST) or not (
            self.supports_range_table_partitioning()
            or self.supports_list_table_partitioning()
        ):
            reason = (
                f"{word} partitions have no DETACH; exchange into a plain table "
                "then drop the partition"
            )
            return _refused(
                request,
                PartitionDetachSuggestion,
                alternatives=(PartitionOperation.EXCHANGE, PartitionOperation.DROP),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        if table is None or target is None:
            return _refused(
                request,
                PartitionDetachSuggestion,
                alternatives=(PartitionOperation.ADD,),
                honoured=honoured,
                reasons=reasons,
            )
        names = self._partition_names(request)
        if names is None:
            return _no_action(
                request,
                PartitionDetachSuggestion,
                honoured=honoured,
                reasons={PartitionProperty.NAMES: "no partition names were supplied"},
            )
        if not self.supports_exchange_partition():
            reason = "this server does not support EXCHANGE PARTITION"
            return _refused(
                request,
                PartitionDetachSuggestion,
                alternatives=(PartitionOperation.BUILD,),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        if not self.supports_drop_partition():
            reason = "this server does not support DROP PARTITION"
            return _refused(
                request,
                PartitionDetachSuggestion,
                alternatives=(PartitionOperation.EXCHANGE, PartitionOperation.DROP),
                honoured=honoured,
                reasons={PartitionProperty.NAMES: reason},
            )
        if len(names) != 1:
            return _refused(
                request,
                PartitionDetachSuggestion,
                alternatives=(PartitionOperation.EXCHANGE, PartitionOperation.DROP),
                honoured=honoured,
                reasons={
                    PartitionProperty.NAMES: (
                        "DETACH exchanges into one table, so it takes exactly one "
                        "partition name"
                    )
                },
            )
        honoured.append(PartitionProperty.NAMES)
        honoured.append(PartitionProperty.TARGET)
        return _valued(
            request,
            PartitionDetachSuggestion,
            (
                MySQLExchangePartitionExpression(self, table, names[0], target),
                MySQLDropPartitionExpression(self, table, names),
            ),
            honoured=tuple(honoured),
        )
