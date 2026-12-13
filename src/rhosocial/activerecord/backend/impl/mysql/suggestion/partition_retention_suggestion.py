# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_retention_suggestion.py
"""MySQL's RANGE-partition retention suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionOperation,
    PartitionProperty,
    PartitionRetentionRequest,
    PartitionRetentionSuggestion,
)
from ..expression.query_parts.partition import MySQLDropPartitionExpression
from ._common import (
    _MAXVALUE,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _comparable,
    _compare,
    _no_action,
    _refused,
    _upper_bound_value,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionRetentionSuggestionMixin"]

_ALL_PROPERTIES = (
    PartitionProperty.STRATEGY,
    PartitionProperty.CUTOFF,
    PartitionProperty.DEFINITIONS,
    PartitionProperty.TABLE,
)


class MySQLPartitionRetentionSuggestionMixin(MySQLPartitionSuggestionBase):
    """Drop expired RANGE partitions while preserving at least one partition."""

    def suggest_partition_retention(
        self, request: PartitionRetentionRequest
    ) -> PartitionRetentionSuggestion:
        table = self._suggestion_table(request.table)
        word = _word(request.strategy)
        if (
            table is None
            or word not in _RANGE
            or not self.supports_range_table_partitioning()
        ):
            honoured = []
            reasons = {}
            if word in _RANGE:
                honoured.append(PartitionProperty.STRATEGY)
            else:
                reasons[PartitionProperty.STRATEGY] = (
                    f"retention applies to RANGE partitions only, not {word}"
                )
            if table is None:
                reasons[PartitionProperty.TABLE] = "no target table was named"
            else:
                honoured.append(PartitionProperty.TABLE)
            return _refused(
                request,
                PartitionRetentionSuggestion,
                honoured=honoured,
                reasons=reasons,
            )
        definitions = self._suggestion_definitions(request.definitions)
        cutoff = request.cutoff
        if not definitions or cutoff is None:
            honoured = [PartitionProperty.STRATEGY, PartitionProperty.TABLE]
            reasons = {}
            if cutoff is None:
                reasons[PartitionProperty.CUTOFF] = "no cutoff was supplied"
            else:
                honoured.append(PartitionProperty.CUTOFF)
            if not definitions:
                reasons[PartitionProperty.DEFINITIONS] = "no partition definitions were supplied"
            else:
                honoured.append(PartitionProperty.DEFINITIONS)
            return _refused(
                request,
                PartitionRetentionSuggestion,
                honoured=honoured,
                reasons=reasons,
            )
        if not self.supports_drop_partition():
            return _refused(
                request,
                PartitionRetentionSuggestion,
                alternatives=(PartitionOperation.DROP,),
                honoured=_ALL_PROPERTIES,
                reasons={
                    PartitionProperty.DEFINITIONS: ("this server does not support DROP PARTITION")
                },
            )
        try:
            threshold = _comparable(cutoff)
            candidates = []
            for definition in definitions:
                if definition.less_than is None:
                    return _refused(
                        request,
                        PartitionRetentionSuggestion,
                        honoured=(
                            PartitionProperty.STRATEGY,
                            PartitionProperty.CUTOFF,
                            PartitionProperty.TABLE,
                        ),
                        reasons={
                            PartitionProperty.DEFINITIONS: (
                                f"partition {definition.name!r} has no upper bound"
                            )
                        },
                    )
                bound = _upper_bound_value(definition)
                if bound is _MAXVALUE:
                    continue
                if _compare(_comparable(bound), threshold) <= 0:
                    candidates.append(definition.name)
        except (TypeError, ValueError) as error:
            return _refused(
                request,
                PartitionRetentionSuggestion,
                honoured=(
                    PartitionProperty.STRATEGY,
                    PartitionProperty.DEFINITIONS,
                    PartitionProperty.TABLE,
                ),
                reasons={
                    PartitionProperty.CUTOFF: (
                        f"cutoff {cutoff!r} cannot be compared with partition bounds: {error}"
                    )
                },
            )
        if not candidates:
            return _no_action(
                request,
                PartitionRetentionSuggestion,
                honoured=_ALL_PROPERTIES,
            )
        if len(candidates) == len(definitions):
            # MySQL refuses to drop the last partition of a table.
            candidates = candidates[:-1]
            if not candidates:
                return _no_action(
                    request,
                    PartitionRetentionSuggestion,
                    honoured=_ALL_PROPERTIES,
                )
        operation = MySQLDropPartitionExpression(self, table, candidates)
        return _valued(
            request,
            PartitionRetentionSuggestion,
            (operation,),
            honoured=_ALL_PROPERTIES,
        )
