# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_build_suggestion.py
"""MySQL's partition build suggestion.

Suggests the inline ``PARTITION BY`` clause for CREATE TABLE as a real chain of
this backend's clause nodes. RANGE/LIST need keys and definitions and may carry a
``SUBPARTITION BY`` clause when the request declares one (``request.subpartition``,
a ``PartitionSubpartition``); HASH/KEY take a partition count (KEY may have no
keys). An unknown strategy, an incomplete request, or a subpartition this server
cannot spell answers explicit ``False`` naming what is wrong.
"""

from __future__ import annotations

from typing import Dict, Union

from ....expression.bases import BaseExpression
from ....suggestion import PartitionBuildSuggestion, PartitionRequest
from ....suggestion.definitions import PartitionProperty, PartitionStrategy
from ....suggestion.definitions import PartitionSubpartition, partition_property_reports
from ..expression.query_parts.partition import (
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLSubpartitionClause,
    MySQLSubpartitionStrategy,
)
from ._common import (
    _ALL_STRATEGIES,
    _HASH,
    _LINEAR,
    _LIST,
    _RANGE,
    _SUBPARTITION_STRATEGIES,
    MySQLPartitionSuggestionBase,
    _word,
)

__all__ = ["MySQLPartitionBuildSuggestionMixin"]

#: The words this backend spells, in the order its DDL writes them. The
#: vocabulary a refusal names, now that ``alternatives`` carries fallback kinds
#: rather than strategy words.
_SUPPORTED_STRATEGIES = (
    PartitionStrategy.RANGE.value,
    PartitionStrategy.RANGE_COLUMNS.value,
    PartitionStrategy.LIST.value,
    PartitionStrategy.LIST_COLUMNS.value,
    PartitionStrategy.HASH.value,
    PartitionStrategy.LINEAR_HASH.value,
    PartitionStrategy.KEY.value,
    PartitionStrategy.LINEAR_KEY.value,
)

_CLAUSE_CLASSES = {
    PartitionStrategy.RANGE.value: MySQLPartitionByRange,
    PartitionStrategy.RANGE_COLUMNS.value: MySQLPartitionByRangeColumns,
    PartitionStrategy.LIST.value: MySQLPartitionByList,
    PartitionStrategy.LIST_COLUMNS.value: MySQLPartitionByListColumns,
}


class MySQLPartitionBuildSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest the inline ``PARTITION BY`` clause for CREATE TABLE."""

    def suggest_partition_build(self, request: PartitionRequest) -> PartitionBuildSuggestion:
        """Suggest the inline ``PARTITION BY`` clause for CREATE TABLE."""
        word = _word(request.strategy)
        if word not in _ALL_STRATEGIES:
            reason = (
                f"{word or 'the given'} is not a MySQL partition strategy; this backend "
                f"spells {', '.join(_SUPPORTED_STRATEGIES)}"
            )
            return PartitionBuildSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested, (), {PartitionProperty.STRATEGY: reason}
                ),
            )

        if word in _RANGE or word in _LIST:
            keys = self._suggestion_keys(request)
            definitions = self._suggestion_definitions(request)
            if not keys or not definitions:
                reasons: Dict[str, str] = {}
                honoured = [PartitionProperty.STRATEGY]
                if keys:
                    honoured.append(PartitionProperty.KEYS)
                else:
                    reasons[PartitionProperty.KEYS] = "no partitioning keys were supplied"
                if definitions:
                    honoured.append(PartitionProperty.DEFINITIONS)
                else:
                    reasons[PartitionProperty.DEFINITIONS] = (
                        "no partition definitions were supplied"
                    )
                return PartitionBuildSuggestion(
                    False,
                    reason="; ".join(reasons.values()),
                    property_reports=partition_property_reports(
                        request.requested, honoured, reasons
                    ),
                )
            honoured = [
                PartitionProperty.STRATEGY,
                PartitionProperty.KEYS,
                PartitionProperty.DEFINITIONS,
            ]
            subpartition_by = None
            if request.subpartition is not None:
                built = self._subpartition_by(request.subpartition)
                if isinstance(built, str):
                    return PartitionBuildSuggestion(
                        False,
                        reason=built,
                        property_reports=partition_property_reports(
                            request.requested,
                            honoured,
                            {PartitionProperty.SUBPARTITION: built},
                        ),
                    )
                subpartition_by = built
                honoured.append(PartitionProperty.SUBPARTITION)
            clause: BaseExpression = _CLAUSE_CLASSES[word](
                self,
                keys,
                partitions=definitions,
                subpartition_by=subpartition_by,
            )
            return PartitionBuildSuggestion(
                (clause,),
                property_reports=partition_property_reports(request.requested, honoured),
            )

        count = request.count
        if count is not None and (not isinstance(count, int) or count <= 0):
            reason = f"partitions_count must be a positive integer, got {count!r}"
            return PartitionBuildSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (PartitionProperty.STRATEGY,),
                    {
                        PartitionProperty.COUNT: reason,
                        PartitionProperty.KEYS: (
                            "keys were not evaluated because the count is invalid"
                        ),
                    },
                ),
            )
        linear = word in _LINEAR
        if word in _HASH:
            keys = self._suggestion_keys(request)
            if not keys:
                reason = "HASH needs at least one key column"
                return PartitionBuildSuggestion(
                    False,
                    reason=reason,
                    property_reports=partition_property_reports(
                        request.requested,
                        (PartitionProperty.STRATEGY, PartitionProperty.COUNT),
                        {PartitionProperty.KEYS: reason},
                    ),
                )
            clause = MySQLPartitionByHash(
                self,
                keys,
                partitions_count=count,
                linear=linear,
            )
        else:
            # KEY / LINEAR KEY -- an empty key list is legal (KEY()).
            clause = MySQLPartitionByKey(
                self,
                self._suggestion_keys(request),
                partitions_count=count,
                linear=linear,
            )
        # HASH/KEY parents honour no definitions: a count names the layout.
        algorithm_honoured = (
            PartitionProperty.STRATEGY,
            PartitionProperty.KEYS,
            PartitionProperty.COUNT,
        )
        if request.subpartition is not None:
            reason = (
                f"MySQL can only subpartition RANGE/LIST parents; a {word} parent "
                "cannot carry a SUBPARTITION BY clause"
            )
            return PartitionBuildSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    algorithm_honoured,
                    {PartitionProperty.SUBPARTITION: reason},
                ),
            )
        return PartitionBuildSuggestion(
            (clause,),
            property_reports=partition_property_reports(request.requested, algorithm_honoured),
        )

    def _subpartition_by(
        self, subpartition: PartitionSubpartition
    ) -> Union[MySQLSubpartitionClause, str]:
        """Build the ``SUBPARTITION BY`` node, or the reason there is none.

        MySQL subpartitions with HASH/KEY only, and ``SUBPARTITION BY KEY``
        names its column explicitly -- unlike ``PARTITION BY KEY`` it has no
        default -- so every unusable declaration is answered with a reason
        naming its own cause, never a silently omitted clause.

        Returns:
            The clause node to append to the parent partition clause, or a
            refusal reason when this server cannot spell the declaration.
        """
        if not self.supports_subpartitioning():
            return "this server does not support subpartitioning"
        word = _word(subpartition.strategy)
        if word not in _SUBPARTITION_STRATEGIES:
            return (
                f"{word or 'the given'} is not a MySQL subpartition strategy; "
                "MySQL and MariaDB support only HASH and KEY subpartitioning"
            )
        keys = self._suggestion_keys(subpartition)
        if not keys:
            return "SUBPARTITION BY HASH/KEY needs at least one usable key column"
        if len(keys) > 1:
            return (
                "this backend's SUBPARTITION BY node spans a single expression; "
                f"{len(keys)} keys were supplied"
            )
        count = subpartition.count
        if count is not None and (not isinstance(count, int) or count <= 0):
            return f"subpartitions count must be a positive integer, got {count!r}"
        if subpartition.definitions:
            return (
                "explicit subpartition definitions ride on each partition definition "
                "(its own subpartitions); the SUBPARTITION BY template cannot carry "
                "them"
            )
        return MySQLSubpartitionClause(
            self,
            MySQLSubpartitionStrategy(word),
            expression=keys[0],
            count=count,
        )