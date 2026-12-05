# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_retention_suggestion.py
"""MySQL's partition retention suggestion.

Suggests a DROP PARTITION chain for RANGE partitions whose upper bound is at or
below the request's inclusive ``cutoff``. The newest partition is always kept,
because MySQL refuses to drop the last partition of a table. Tri-state: a real
chain, ``False`` when the strategy/request cannot be answered, or ``None`` when
nothing needs dropping.
"""

from __future__ import annotations

from typing import Dict, List

from ....suggestion import PartitionRequest, PartitionRetentionSuggestion
from ....suggestion.definitions import PartitionProperty
from ....suggestion.definitions import partition_property_reports
from ..expression.query_parts.partition import MySQLDropPartitionExpression
from ._common import (
    _MAXVALUE,
    _RANGE,
    MySQLPartitionSuggestionBase,
    _comparable,
    _compare,
    _upper_bound_value,
    _word,
)

__all__ = ["MySQLPartitionRetentionSuggestionMixin"]


class MySQLPartitionRetentionSuggestionMixin(MySQLPartitionSuggestionBase):
    """Suggest DROP PARTITION for RANGE partitions older than a cutoff."""

    def suggest_partition_retention(
        self,
        request: PartitionRequest,
    ) -> PartitionRetentionSuggestion:
        """Suggest a DROP PARTITION chain for RANGE partitions older than the cutoff."""
        table = self._suggestion_table(request)
        word = _word(request.strategy)
        if table is None or word not in _RANGE:
            reasons: Dict[str, str] = {}
            honoured = []
            if word in _RANGE:
                honoured.append(PartitionProperty.STRATEGY)
            else:
                reasons[PartitionProperty.STRATEGY] = (
                    f"retention applies to RANGE partitions only, not {word}"
                )
            if table is None:
                reasons[PartitionProperty.TABLE] = "no target table was named in the plan"
            else:
                honoured.append(PartitionProperty.TABLE)
            reasons[PartitionProperty.CUTOFF] = (
                "cutoff was not evaluated because the plan cannot be answered"
            )
            reasons[PartitionProperty.DEFINITIONS] = (
                "definitions were not evaluated because the plan cannot be answered"
            )
            return PartitionRetentionSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(request.requested, honoured, reasons),
            )
        definitions = self._suggestion_definitions(request)
        cutoff = request.cutoff
        if not definitions or cutoff is None:
            reasons = {}
            honoured = [PartitionProperty.STRATEGY, PartitionProperty.TABLE]
            if cutoff is None:
                reasons[PartitionProperty.CUTOFF] = "no cutoff was supplied"
            else:
                honoured.append(PartitionProperty.CUTOFF)
            if not definitions:
                reasons[PartitionProperty.DEFINITIONS] = "no partition definitions were supplied"
            else:
                honoured.append(PartitionProperty.DEFINITIONS)
            return PartitionRetentionSuggestion(
                False,
                reason="; ".join(reasons.values()),
                property_reports=partition_property_reports(request.requested, honoured, reasons),
            )
        if not self.supports_drop_partition():
            # Every requested property is valid; only the server capability is missing.
            return PartitionRetentionSuggestion(
                False,
                reason="this server does not support DROP PARTITION",
                property_reports=partition_property_reports(
                    request.requested,
                    (
                        PartitionProperty.STRATEGY,
                        PartitionProperty.CUTOFF,
                        PartitionProperty.DEFINITIONS,
                        PartitionProperty.TABLE,
                    ),
                ),
            )

        try:
            threshold = _comparable(cutoff)
            candidates: List[str] = []
            for definition in definitions:
                if definition.less_than is None:
                    reason = f"partition {definition.name!r} has no upper bound to compare"
                    return PartitionRetentionSuggestion(
                        False,
                        reason=reason,
                        property_reports=partition_property_reports(
                            request.requested,
                            (
                                PartitionProperty.STRATEGY,
                                PartitionProperty.CUTOFF,
                                PartitionProperty.TABLE,
                            ),
                            {PartitionProperty.DEFINITIONS: reason},
                        ),
                    )
                bound = _upper_bound_value(definition)
                if bound is _MAXVALUE:
                    continue
                if _compare(_comparable(bound), threshold) <= 0:
                    candidates.append(definition.name)
        except (TypeError, ValueError) as error:
            reason = f"cutoff {cutoff!r} cannot be compared with the partition bounds: {error}"
            return PartitionRetentionSuggestion(
                False,
                reason=reason,
                property_reports=partition_property_reports(
                    request.requested,
                    (
                        PartitionProperty.STRATEGY,
                        PartitionProperty.DEFINITIONS,
                        PartitionProperty.TABLE,
                    ),
                    {PartitionProperty.CUTOFF: reason},
                ),
            )

        if not candidates:
            return PartitionRetentionSuggestion(
                None,
                property_reports=partition_property_reports(
                    request.requested,
                    (
                        PartitionProperty.STRATEGY,
                        PartitionProperty.CUTOFF,
                        PartitionProperty.DEFINITIONS,
                        PartitionProperty.TABLE,
                    ),
                ),
            )
        if len(candidates) == len(definitions):
            # MySQL refuses to drop the last partition of a table.
            candidates = candidates[:-1]
            if not candidates:
                return PartitionRetentionSuggestion(
                    None,
                    property_reports=partition_property_reports(
                        request.requested,
                        (
                            PartitionProperty.STRATEGY,
                            PartitionProperty.CUTOFF,
                            PartitionProperty.DEFINITIONS,
                            PartitionProperty.TABLE,
                        ),
                    ),
                )
        drop = MySQLDropPartitionExpression(self, table, candidates)
        return PartitionRetentionSuggestion(
            (drop,),
            property_reports=partition_property_reports(
                request.requested,
                (
                    PartitionProperty.STRATEGY,
                    PartitionProperty.CUTOFF,
                    PartitionProperty.DEFINITIONS,
                    PartitionProperty.TABLE,
                ),
            ),
        )