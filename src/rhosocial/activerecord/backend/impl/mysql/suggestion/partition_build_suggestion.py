# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_build_suggestion.py
"""MySQL's answer to the ``partition_build`` suggestion."""

from __future__ import annotations

from ....suggestion import PartitionBuildRequest, PartitionBuildSuggestion, PartitionProperty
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
    _HASH,
    _KEY,
    _LINEAR,
    _LIST,
    _RANGE,
    _SUBPARTITION_STRATEGIES,
    MySQLPartitionSuggestionBase,
    _refused,
    _valued,
    _word,
)

__all__ = ["MySQLPartitionBuildSuggestionMixin"]

_RANGE_CLAUSES = {
    "RANGE": MySQLPartitionByRange,
    "RANGE COLUMNS": MySQLPartitionByRangeColumns,
    "LIST": MySQLPartitionByList,
    "LIST COLUMNS": MySQLPartitionByListColumns,
}


class MySQLPartitionBuildSuggestionMixin(MySQLPartitionSuggestionBase):
    """Spell ``PARTITION BY`` and an optional ``SUBPARTITION BY`` clause."""

    def suggest_partition_build(self, request: PartitionBuildRequest) -> PartitionBuildSuggestion:
        word = _word(request.strategy)
        definitions = self._suggestion_definitions(request.definitions)
        if word in _RANGE | _LIST and (
            self.supports_range_table_partitioning() or self.supports_list_table_partitioning()
        ):
            keys = self._suggestion_keys(request.keys)
            honoured = [PartitionProperty.STRATEGY]
            reasons = {}
            if keys:
                honoured.append(PartitionProperty.KEYS)
            else:
                reasons[PartitionProperty.KEYS] = (
                    f"{word} partitioning needs at least one key column"
                )
            if definitions:
                honoured.append(PartitionProperty.DEFINITIONS)
            else:
                reasons[PartitionProperty.DEFINITIONS] = (
                    f"{word} partitioning needs explicit partition definitions"
                )
            if reasons:
                return _refused(
                    request,
                    PartitionBuildSuggestion,
                    honoured=honoured,
                    reasons=reasons,
                )
            subpartition_by = None
            if request.subpartition is not None:
                clause = self._subpartition_by(request.subpartition)
                if isinstance(clause, str):
                    return _refused(
                        request,
                        PartitionBuildSuggestion,
                        honoured=honoured,
                        reasons={PartitionProperty.SUBPARTITION: clause},
                    )
                subpartition_by = clause
                honoured.append(PartitionProperty.SUBPARTITION)
            clause = _RANGE_CLAUSES[word](
                self,
                keys,
                partitions=definitions,
                subpartition_by=subpartition_by,
            )
            return _valued(request, PartitionBuildSuggestion, (clause,), honoured=honoured)

        if word not in _HASH | _KEY:
            return _refused(
                request,
                PartitionBuildSuggestion,
                reasons={PartitionProperty.STRATEGY: f"{word} is not a MySQL strategy"},
            )
        count = request.count
        if count is not None and (
            not isinstance(count, int) or isinstance(count, bool) or count <= 0
        ):
            reason = f"partitions_count must be a positive integer, got {count!r}"
            return _refused(
                request,
                PartitionBuildSuggestion,
                honoured=(PartitionProperty.STRATEGY,),
                reasons={PartitionProperty.COUNT: reason},
            )
        keys = self._suggestion_keys(request.keys)
        if word in _HASH and not keys:
            reason = "HASH needs at least one key column"
            return _refused(
                request,
                PartitionBuildSuggestion,
                honoured=(PartitionProperty.STRATEGY, PartitionProperty.COUNT),
                reasons={PartitionProperty.KEYS: reason},
            )
        honoured = [
            PartitionProperty.STRATEGY,
            PartitionProperty.KEYS,
            PartitionProperty.COUNT,
        ]
        if request.subpartition is not None:
            reason = f"a {word} parent cannot carry a SUBPARTITION BY clause"
            return _refused(
                request,
                PartitionBuildSuggestion,
                honoured=honoured,
                reasons={PartitionProperty.SUBPARTITION: reason},
            )
        linear = word in _LINEAR
        if word in _HASH:
            clause = MySQLPartitionByHash(self, keys, partitions_count=count, linear=linear)
        else:
            # MySQL accepts KEY() and uses the table's primary-key columns.
            clause = MySQLPartitionByKey(self, keys, partitions_count=count, linear=linear)
        return _valued(request, PartitionBuildSuggestion, (clause,), honoured=honoured)

    def _subpartition_by(self, subpartition):
        """Return a ``SUBPARTITION BY`` node or a property-report explanation."""
        if not self.supports_subpartitioning():
            return "this server does not support subpartitioning"
        word = _word(subpartition.strategy)
        if word not in _SUBPARTITION_STRATEGIES:
            return f"{word or 'the given'} is not a MySQL subpartition strategy"
        keys = self._suggestion_keys(subpartition.keys)
        if not keys:
            return "SUBPARTITION BY HASH/KEY needs at least one usable key column"
        count = subpartition.count
        if count is not None and (
            not isinstance(count, int) or isinstance(count, bool) or count <= 0
        ):
            return f"subpartitions count must be a positive integer, got {count!r}"
        if subpartition.definitions:
            return "explicit subpartition definitions belong to each partition definition"
        return MySQLSubpartitionClause(
            self, MySQLSubpartitionStrategy(word), keys=keys, count=count
        )
