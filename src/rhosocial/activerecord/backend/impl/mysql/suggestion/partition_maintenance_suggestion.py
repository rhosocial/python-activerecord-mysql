# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_maintenance_suggestion.py
"""MySQL's partition-maintenance answers.

One protocol, one method, nineteen operations: the request's ``operation``
field chooses the branch that answers, so a new operation needs no new protocol
and a backend that answers it is never structurally absent for it.

The split from the eight per-lifecycle mixins is behaviour-neutral for
build/add/drop/split/merge/retention/table-drop; the old ``table_alter`` mode
field is gone and its two modes are now two operations -- ``remove_partitioning``
and ``coalesce`` -- so a caller asks for one of them by name instead of passing
a mode. ``REORGANIZE PARTITION`` stays MySQL's *mechanism* for split and for the
in-place reorganization variant of add; it is named in ``reason`` rather than
becoming an operation of its own.
"""

from __future__ import annotations

from typing import List

from ....expression import DropTableStatement
from ....suggestion import (
    PartitionFallback,
    PartitionOperation,
    PartitionProperty,
    PartitionRequest,
    partition_no_action,
    partition_refusal,
    partition_valued,
)
from ..expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLAnalyzePartitionExpression,
    MySQLCheckPartitionExpression,
    MySQLCoalescePartitionExpression,
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLOptimizePartitionExpression,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLRebuildPartitionExpression,
    MySQLRemovePartitioningExpression,
    MySQLReorganizePartitionExpression,
    MySQLRepairPartitionExpression,
    MySQLSubpartitionClause,
    MySQLSubpartitionStrategy,
    MySQLTruncatePartitionExpression,
)
from ._common import (
    _HASH,
    _KEY,
    _LINEAR,
    _LIST,
    _MAXVALUE,
    _RANGE,
    _SUBPARTITION_STRATEGIES,
    MySQLPartitionSuggestionBase,
    _comparable,
    _compare,
    _upper_bound_value,
    _word,
)

__all__ = ["MySQLPartitionMaintenanceSuggestionMixin"]


#: The clause class each range/list strategy spells.
_RANGE_CLAUSES = {
    "RANGE": MySQLPartitionByRange,
    "RANGE COLUMNS": MySQLPartitionByRangeColumns,
    "LIST": MySQLPartitionByList,
    "LIST COLUMNS": MySQLPartitionByListColumns,
}


class MySQLPartitionMaintenanceSuggestionMixin(MySQLPartitionSuggestionBase):
    """Answer every partition-maintenance operation MySQL can express."""

    def suggest_partition_maintenance(self, request: PartitionRequest):
        """Dispatch on ``request.operation`` to the branch that spells it."""
        handler = _OPERATIONS.get(request.operation)
        if handler is None:
            return partition_refusal(
                request, f"{request.operation} is not a MySQL partition operation"
            )
        return handler(self, request)

    # -- helpers shared by several branches -------------------------------- #

    def _named_table(self, request):
        """The target table, or the refusal reason when none was named."""
        table = self._suggestion_table(request)
        return table

    def _partition_names(self, request, table_reason):
        """The partition names a request names, or ``None`` when it names none."""
        raw = request.names or None
        if raw is None:
            raw = [request.source] if request.source else None
        return [str(name) for name in raw] if raw else None

    @staticmethod
    def _one_target(value):
        """The single table a target tuple names, or ``None`` when it names none."""
        if value is None:
            return None
        if isinstance(value, (list, tuple)):
            return value[0] if len(value) == 1 else value
        return value


# -- build ------------------------------------------------------------------ #


def _build(self, request):
    """PARTITION BY at CREATE time; definitions and (HASH/KEY) counts."""
    word = _word(request.strategy)
    definitions = self._suggestion_definitions(request)
    if word in _RANGE | _LIST:
        if not definitions:
            reason = f"{word} partitioning needs explicit partition definitions"
            return partition_refusal(
                request,
                reason,
                reasons={PartitionProperty.DEFINITIONS: reason},
            )
        keys = self._suggestion_keys(request) or []
        honoured = [PartitionProperty.STRATEGY, PartitionProperty.DEFINITIONS]
        subpartition_by = None
        if request.subpartition is not None:
            clause = _subpartition_by(self, request.subpartition)
            if isinstance(clause, str):
                return partition_refusal(
                    request,
                    clause,
                    honoured=(PartitionProperty.STRATEGY, PartitionProperty.DEFINITIONS),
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
        return partition_valued(request, (clause,), honoured=tuple(honoured))

    count = request.count
    if count is not None and (not isinstance(count, int) or count <= 0):
        reason = f"partitions_count must be a positive integer, got {count!r}"
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.STRATEGY,),
            reasons={
                PartitionProperty.COUNT: reason,
                PartitionProperty.KEYS: "keys were not evaluated because the count is invalid",
            },
        )
    linear = word in _LINEAR
    if word in _HASH:
        keys = self._suggestion_keys(request)
        if not keys:
            reason = "HASH needs at least one key column"
            return partition_refusal(
                request,
                reason,
                honoured=(PartitionProperty.STRATEGY, PartitionProperty.COUNT),
                reasons={PartitionProperty.KEYS: reason},
            )
        clause = MySQLPartitionByHash(self, keys, partitions_count=count, linear=linear)
    else:
        # KEY / LINEAR KEY -- an empty key list is legal (KEY()).
        clause = MySQLPartitionByKey(
            self, self._suggestion_keys(request), partitions_count=count, linear=linear
        )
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
        return partition_refusal(
            request,
            reason,
            honoured=algorithm_honoured,
            reasons={PartitionProperty.SUBPARTITION: reason},
        )
    return partition_valued(request, (clause,), honoured=algorithm_honoured)


def _subpartition_by(self, subpartition):
    """The ``SUBPARTITION BY`` node, or the reason there is none."""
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
    count = subpartition.count
    if count is not None and (not isinstance(count, int) or count <= 0):
        return f"subpartitions count must be a positive integer, got {count!r}"
    if subpartition.definitions:
        return (
            "explicit subpartition definitions ride on each partition definition "
            "(its own subpartitions); the SUBPARTITION BY template cannot carry them"
        )
    return MySQLSubpartitionClause(
        self, MySQLSubpartitionStrategy(word), keys=keys, count=count
    )


# -- add -------------------------------------------------------------------- #


def _add(self, request):
    """ADD PARTITION above the maximum, or REORGANIZE PARTITION inside a range."""
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(
            request,
            reason,
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.DEFINITIONS: (
                    "definitions were not evaluated because the target table is missing"
                ),
            },
        )
    word = _word(request.strategy)
    if word not in _RANGE | _LIST:
        reason = (
            f"{word} growth uses 'ADD PARTITION PARTITIONS n', for which this backend "
            "has no expression node"
        )
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE,),
            reasons={PartitionProperty.DEFINITIONS: reason},
        )

    partition = request.source
    into = self._suggestion_definitions(request, "target")
    if partition is not None and into:
        if not self.supports_reorganize_partition():
            reason = "this server does not support REORGANIZE PARTITION"
            return partition_refusal(
                request,
                reason,
                honoured=(PartitionProperty.TABLE,),
                reasons={PartitionProperty.DEFINITIONS: reason},
            )
        return partition_valued(
            request,
            (
                MySQLReorganizePartitionExpression(
                    self, table, str(partition), into
                ),
            ),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.DEFINITIONS,
            ),
        )

    definitions = self._suggestion_definitions(request)
    if definitions and self.supports_add_partition():
        return partition_valued(
            request,
            (MySQLAddPartitionExpression(self, table, definitions),),
            honoured=(PartitionProperty.TABLE, PartitionProperty.DEFINITIONS),
        )
    reason = (
        "no partition definitions were supplied"
        if not definitions
        else "this server does not support ADD PARTITION"
    )
    return partition_refusal(
        request,
        reason,
        honoured=(PartitionProperty.TABLE,),
        reasons={PartitionProperty.DEFINITIONS: reason},
    )


# -- drop ------------------------------------------------------------------- #


def _drop(self, request):
    """DROP PARTITION for one or more named RANGE/LIST partitions."""
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(
            request,
            reason,
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.NAMES: (
                    "names were not evaluated because the target table is missing"
                ),
            },
        )
    if _word(request.strategy) not in _RANGE | _LIST:
        reason = (
            f"{_word(request.strategy)} partitions shrink via COALESCE PARTITION "
            "(the coalesce operation), not DROP PARTITION"
        )
        return partition_refusal(
            request,
            reason,
            alternatives=(PartitionFallback.COALESCE,),
            honoured=(PartitionProperty.TABLE,),
            reasons={PartitionProperty.NAMES: reason},
        )
    names = self._partition_names(request, "drop")
    if names is None:
        return partition_no_action(
            request,
            "no partition names were supplied, so there is nothing to drop",
            honoured=(PartitionProperty.TABLE,),
        )
    if not self.supports_drop_partition():
        reason = "this server does not support DROP PARTITION"
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE,),
            reasons={PartitionProperty.NAMES: reason},
        )
    return partition_valued(
        request,
        (MySQLDropPartitionExpression(self, table, names),),
        honoured=(PartitionProperty.TABLE, PartitionProperty.NAMES),
    )


# -- truncate / analyze / check / optimize / rebuild / repair --------------- #


def _named_partitions(self, request, expression_class, capability, label):
    """The shared shape of a single ALTER TABLE ... <X> PARTITION operation.

    Every one of these names a table and a list of partitions, and every one
    is gated by its own capability probe, so they share this branch and differ
    only in the expression class and the probe.
    """
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(
            request,
            reason,
            honoured=(),
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.NAMES: (
                    "names were not evaluated because the target table is missing"
                ),
            },
        )
    names = self._partition_names(request, label)
    if names is None:
        return partition_no_action(
            request,
            f"no partition names were supplied, so no {label} is needed",
            honoured=(PartitionProperty.TABLE,),
        )
    if not capability:
        reason = f"this server does not support {label} PARTITION"
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE,),
            alternatives=(PartitionFallback.REBUILD,),
            reasons={PartitionProperty.NAMES: reason},
        )
    return partition_valued(
        request,
        (expression_class(self, table, names),),
        honoured=(PartitionProperty.TABLE, PartitionProperty.NAMES),
    )


def _truncate(self, request):
    """TRUNCATE PARTITION -- empty partitions, keep their definitions."""
    return _named_partitions(
        self,
        request,
        MySQLTruncatePartitionExpression,
        self.supports_truncate_partition(),
        "TRUNCATE",
    )


def _analyze(self, request):
    """ANALYZE PARTITION -- refresh statistics for named partitions."""
    return _named_partitions(
        self,
        request,
        MySQLAnalyzePartitionExpression,
        self.supports_analyze_partition(),
        "ANALYZE",
    )


def _check(self, request):
    """CHECK PARTITION -- check named partitions' data/index consistency."""
    return _named_partitions(
        self,
        request,
        MySQLCheckPartitionExpression,
        self.supports_check_partition(),
        "CHECK",
    )


def _optimize(self, request):
    """OPTIMIZE PARTITION -- reclaim or compact named partitions' storage."""
    return _named_partitions(
        self,
        request,
        MySQLOptimizePartitionExpression,
        self.supports_optimize_partition(),
        "OPTIMIZE",
    )


def _rebuild(self, request):
    """REBUILD PARTITION -- rebuild named partitions' storage."""
    return _named_partitions(
        self,
        request,
        MySQLRebuildPartitionExpression,
        self.supports_rebuild_partition(),
        "REBUILD",
    )


def _repair(self, request):
    """REPAIR PARTITION -- repair named partitions."""
    return _named_partitions(
        self,
        request,
        MySQLRepairPartitionExpression,
        self.supports_repair_partition(),
        "REPAIR",
    )


# -- retention -------------------------------------------------------------- #


def _retention(self, request):
    """DROP PARTITION for RANGE partitions at or below the cutoff."""
    table = self._suggestion_table(request)
    word = _word(request.strategy)
    if table is None or word not in _RANGE:
        reasons = {}
        honoured = []
        if word in _RANGE:
            honoured.append(PartitionProperty.STRATEGY)
        else:
            reasons[PartitionProperty.STRATEGY] = (
                f"retention applies to RANGE partitions only, not {word}"
            )
        if table is None:
            reasons[PartitionProperty.TABLE] = "no target table was named in the request"
        else:
            honoured.append(PartitionProperty.TABLE)
        reasons[PartitionProperty.CUTOFF] = (
            "cutoff was not evaluated because the request cannot be answered"
        )
        reasons[PartitionProperty.DEFINITIONS] = (
            "definitions were not evaluated because the request cannot be answered"
        )
        return partition_refusal(
            request, "; ".join(reasons.values()), honoured=tuple(honoured), reasons=reasons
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
        return partition_refusal(
            request, "; ".join(reasons.values()), honoured=tuple(honoured), reasons=reasons
        )
    if not self.supports_drop_partition():
        return partition_refusal(
            request,
            "this server does not support DROP PARTITION",
            honoured=(
                PartitionProperty.STRATEGY,
                PartitionProperty.CUTOFF,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
        )

    try:
        threshold = _comparable(cutoff)
        candidates: List[str] = []
        for definition in definitions:
            if definition.less_than is None:
                reason = f"partition {definition.name!r} has no upper bound to compare"
                return partition_refusal(
                    request,
                    reason,
                    honoured=(
                        PartitionProperty.STRATEGY,
                        PartitionProperty.CUTOFF,
                        PartitionProperty.TABLE,
                    ),
                    reasons={PartitionProperty.DEFINITIONS: reason},
                )
            bound = _upper_bound_value(definition)
            if bound is _MAXVALUE:
                continue
            if _compare(_comparable(bound), threshold) <= 0:
                candidates.append(definition.name)
    except (TypeError, ValueError) as error:
        reason = f"cutoff {cutoff!r} cannot be compared with the partition bounds: {error}"
        return partition_refusal(
            request,
            reason,
            honoured=(
                PartitionProperty.STRATEGY,
                PartitionProperty.DEFINITIONS,
                PartitionProperty.TABLE,
            ),
            reasons={PartitionProperty.CUTOFF: reason},
        )

    everything = (
        PartitionProperty.STRATEGY,
        PartitionProperty.CUTOFF,
        PartitionProperty.DEFINITIONS,
        PartitionProperty.TABLE,
    )
    if not candidates:
        return partition_no_action(
            request,
            "no partition is at or below the cutoff, so nothing needs dropping",
            honoured=everything,
        )
    if len(candidates) == len(definitions):
        # MySQL refuses to drop the last partition of a table.
        candidates = candidates[:-1]
        if not candidates:
            return partition_no_action(
                request,
                "the only candidate is the table's last partition, which MySQL "
                "refuses to drop",
                honoured=everything,
            )
    return partition_valued(
        request,
        (MySQLDropPartitionExpression(self, table, candidates),),
        honoured=everything,
    )


# -- split / merge / coalesce ----------------------------------------------- #


def _split(self, request):
    """REORGANIZE PARTITION -- MySQL's way to split a RANGE/LIST partition."""
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(
            request,
            reason,
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.SOURCE: (
                    "source was not evaluated because the target table is missing"
                ),
                PartitionProperty.TARGET: (
                    "target was not evaluated because the target table is missing"
                ),
            },
        )
    if _word(request.strategy) not in _RANGE | _LIST:
        reason = (
            "only RANGE/LIST partitions can be split; MySQL does it with "
            "REORGANIZE PARTITION"
        )
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE,),
            reasons={PartitionProperty.SOURCE: reason, PartitionProperty.TARGET: reason},
        )
    partition = request.source
    into = self._suggestion_definitions(request, "target")
    if not partition or not into or not self.supports_reorganize_partition():
        reasons = {}
        honoured = [PartitionProperty.TABLE]
        if partition:
            honoured.append(PartitionProperty.SOURCE)
        else:
            reasons[PartitionProperty.SOURCE] = "no source partition was named in the request"
        if into:
            honoured.append(PartitionProperty.TARGET)
        else:
            reasons[PartitionProperty.TARGET] = (
                "no replacement definitions were supplied in 'target'"
            )
        if partition and into:
            reasons[PartitionProperty.SOURCE] = (
                "this server does not support REORGANIZE PARTITION"
            )
            reasons[PartitionProperty.TARGET] = (
                "this server does not support REORGANIZE PARTITION"
            )
        return partition_refusal(
            request,
            "; ".join(reasons.values()),
            honoured=tuple(honoured),
            reasons=reasons,
        )
    return partition_valued(
        request,
        (MySQLReorganizePartitionExpression(self, table, str(partition), into),),
        honoured=(
            PartitionProperty.TABLE,
            PartitionProperty.SOURCE,
            PartitionProperty.TARGET,
        ),
    )


def _merge(self, request):
    """No MERGE PARTITION statement; REORGANIZE is the in-place mechanism."""
    reason = (
        "MySQL has no MERGE PARTITION statement; COALESCE PARTITION only shrinks "
        "HASH/KEY tables by count (the coalesce operation), and REORGANIZE "
        "PARTITION rewrites a range in place"
    )
    return partition_refusal(
        request,
        reason,
        alternatives=(PartitionFallback.COALESCE, PartitionFallback.REORGANIZE),
        honoured=(PartitionProperty.TABLE,),
        reasons={
            PartitionProperty.SOURCE: reason,
            PartitionProperty.TARGET: reason,
            PartitionProperty.STRATEGY: reason,
            PartitionProperty.COUNT: reason,
        },
    )


def _coalesce(self, request):
    """COALESCE PARTITION -- shrink a HASH/KEY table by count."""
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(
            request,
            reason,
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.STRATEGY: (
                    "strategy was not evaluated because the target table is missing"
                ),
                PartitionProperty.COUNT: (
                    "count was not evaluated because the target table is missing"
                ),
            },
        )
    word = _word(request.strategy)
    if word not in _HASH | _KEY:
        reason = "COALESCE PARTITION shrinks HASH/KEY tables only"
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE,),
            reasons={
                PartitionProperty.STRATEGY: f"{word} is not a HASH/KEY strategy",
                PartitionProperty.COUNT: (
                    "count was not evaluated because the strategy is unsupported"
                ),
            },
        )
    if not self.supports_coalesce_partition():
        reason = "this server does not support COALESCE PARTITION"
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE, PartitionProperty.STRATEGY),
            reasons={
                PartitionProperty.COUNT: (
                    "count was not evaluated because the capability is missing"
                )
            },
        )
    count = request.count
    if not isinstance(count, int) or count <= 0:
        reason = f"COALESCE PARTITION needs a positive integer count, got {count!r}"
        return partition_refusal(
            request,
            reason,
            honoured=(PartitionProperty.TABLE, PartitionProperty.STRATEGY),
            reasons={PartitionProperty.COUNT: reason},
        )
    return partition_valued(
        request,
        (MySQLCoalescePartitionExpression(self, table, count),),
        honoured=(
            PartitionProperty.TABLE,
            PartitionProperty.STRATEGY,
            PartitionProperty.COUNT,
        ),
    )


# -- exchange / detach / attach -------------------------------------------- #


def _exchange(self, request):
    """EXCHANGE PARTITION ... WITH TABLE, version-gated by the probes."""
    table = self._suggestion_table(request)
    target = self._suggestion_table({"table": self._one_target(request.target)})
    if table is None or target is None:
        reason = (
            "both the partitioned table and the table to exchange with must be named"
        )
        reasons = {}
        if table is None:
            reasons[PartitionProperty.TABLE] = reason
        if target is None:
            reasons[PartitionProperty.TARGET] = reason
        if request.names:
            honoured = []
        else:
            reasons[PartitionProperty.NAMES] = "names were not evaluated yet"
        honoured = []
        if table is not None:
            honoured.append(PartitionProperty.TABLE)
        if target is not None:
            honoured.append(PartitionProperty.TARGET)
        return partition_refusal(
            request,
            reason,
            honoured=tuple(honoured),
            reasons=reasons,
        )
    names = self._partition_names(request, "EXCHANGE")
    if names is None:
        return partition_no_action(
            request,
            "no partition names were supplied, so there is nothing to exchange",
            honoured=(PartitionProperty.TABLE, PartitionProperty.TARGET),
        )
    if request.validation and not self.supports_exchange_partition_with_validation():
        reason = (
            "this server cannot exchange with validation; exchange without it or "
            "verify the rows by hand"
        )
        return partition_refusal(
            request,
            reason,
            alternatives=(PartitionFallback.EXCHANGE, PartitionFallback.MANUAL_MIGRATION),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.TARGET,
                PartitionProperty.NAMES,
            ),
            reasons={PartitionProperty.VALIDATION: reason},
        )
    if not request.validation and not self.supports_exchange_partition_without_validation():
        reason = (
            "this server requires validation on exchange and cannot exchange "
            "without it"
        )
        return partition_refusal(
            request,
            reason,
            alternatives=(PartitionFallback.EXCHANGE, PartitionFallback.MANUAL_MIGRATION),
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.TARGET,
                PartitionProperty.NAMES,
            ),
            reasons={PartitionProperty.VALIDATION: reason},
        )
    if not self.supports_exchange_partition():
        reason = "this server does not support EXCHANGE PARTITION"
        return partition_refusal(
            request,
            reason,
            honoured=(
                PartitionProperty.TABLE,
                PartitionProperty.TARGET,
                PartitionProperty.NAMES,
            ),
        )
    return partition_valued(
        request,
        (
            MySQLExchangePartitionExpression(
                self,
                table,
                names[0],
                target,
                with_validation=bool(request.validation),
                without_validation=not request.validation,
            ),
        ),
        honoured=(
            PartitionProperty.TABLE,
            PartitionProperty.NAMES,
            PartitionProperty.TARGET,
            PartitionProperty.VALIDATION,
        ),
    )


def _detach(self, request):
    """No DETACH PARTITION: exchange into a plain table, then drop it."""
    return partition_refusal(
        request,
        "MySQL has no DETACH PARTITION; exchange the partition into a plain "
        "table, then drop it",
        alternatives=(PartitionFallback.EXCHANGE, PartitionFallback.DETACH_ATTACH),
        honoured=(
            (PartitionProperty.TABLE,) if self._suggestion_table(request) is not None else ()
        ),
        reasons={
            PartitionProperty.TARGET: "MySQL has no DETACH PARTITION statement",
            PartitionProperty.NAMES: "MySQL has no DETACH PARTITION statement",
            PartitionProperty.CONCURRENTLY: (
                "MySQL has no DETACH PARTITION statement"
            ),
        },
    )


def _attach(self, request):
    """No ATTACH PARTITION: add the partition, then exchange the data in."""
    return partition_refusal(
        request,
        "MySQL has no ATTACH PARTITION; add the partition, then exchange the "
        "standalone table's data into it",
        alternatives=(PartitionFallback.ADD_PARTITION, PartitionFallback.EXCHANGE),
        honoured=(
            (PartitionProperty.TABLE,) if self._suggestion_table(request) is not None else ()
        ),
        reasons={
            PartitionProperty.DEFINITIONS: "MySQL has no ATTACH PARTITION statement",
            PartitionProperty.TARGET: "MySQL has no ATTACH PARTITION statement",
            PartitionProperty.NAMES: "MySQL has no ATTACH PARTITION statement",
        },
    )


# -- remove_partitioning / move / table_drop -------------------------------- #


def _remove_partitioning(self, request):
    """REMOVE PARTITIONING in place, keeping the table."""
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(
            request,
            reason,
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.STRATEGY: (
                    "strategy was not evaluated because the target table is missing"
                ),
            },
        )
    if not self.supports_remove_partitioning():
        return partition_refusal(
            request,
            "this server does not support REMOVE PARTITIONING",
            honoured=(PartitionProperty.TABLE,),
        )
    return partition_valued(
        request,
        (MySQLRemovePartitioningExpression(self, table),),
        honoured=(PartitionProperty.TABLE,),
    )


def _move(self, request):
    """No MOVE PARTITION statement; rebuild is the portable route."""
    table = self._suggestion_table(request)
    return partition_refusal(
        request,
        "MySQL has no MOVE PARTITION statement; rebuild the partition to move "
        "its storage",
        alternatives=(PartitionFallback.REBUILD,),
        honoured=(PartitionProperty.TABLE,) if table is not None else (),
        reasons={
            PartitionProperty.DESTINATION: "MySQL has no MOVE PARTITION statement",
            PartitionProperty.NAMES: "MySQL has no MOVE PARTITION statement",
        },
    )


def _table_drop(self, request):
    """DROP TABLE for the whole partitioned table."""
    table = self._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return partition_refusal(request, reason, reasons={PartitionProperty.TABLE: reason})
    return partition_valued(
        request, (DropTableStatement(self, table),), honoured=(PartitionProperty.TABLE,)
    )


#: operation -> branch. A new ``PartitionOperation`` member with no entry here
#: is answered by the dispatcher with a refusal, never with silence.
_OPERATIONS = {
    PartitionOperation.BUILD: _build,
    PartitionOperation.ADD: _add,
    PartitionOperation.DROP: _drop,
    PartitionOperation.TRUNCATE: _truncate,
    PartitionOperation.DETACH: _detach,
    PartitionOperation.ATTACH: _attach,
    PartitionOperation.EXCHANGE: _exchange,
    PartitionOperation.SPLIT: _split,
    PartitionOperation.MERGE: _merge,
    PartitionOperation.COALESCE: _coalesce,
    PartitionOperation.REMOVE_PARTITIONING: _remove_partitioning,
    PartitionOperation.MOVE: _move,
    PartitionOperation.ANALYZE: _analyze,
    PartitionOperation.CHECK: _check,
    PartitionOperation.OPTIMIZE: _optimize,
    PartitionOperation.REBUILD: _rebuild,
    PartitionOperation.REPAIR: _repair,
    PartitionOperation.RETENTION: _retention,
    PartitionOperation.TABLE_DROP: _table_drop,
}
