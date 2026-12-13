# src/rhosocial/activerecord/backend/impl/mysql/suggestion/_common.py
"""Shared helpers, constants and base class for MySQL's partition maintenance.

The partition-maintenance family answers "how is each partition operation done
here" with expression nodes rather than SQL text. Its branches all read the
same request shape, so that shared knowledge lives here: the
normalisation/boundary helpers, the supported-strategy words, and the
plan-reading class methods carried by :class:`MySQLPartitionSuggestionBase`.

The clause/statement nodes come from this backend's ``expression.query_parts.partition``
module; the per-operation suggestion value objects and the closed vocabularies a
request and an answer speak come from core. Each operation module keeps only its
own decision logic plus its dedicated imports.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING, Any, List, Optional

from ....expression import Column
from ....expression.bases import BaseExpression
from ....expression.objects import Table
from ....expression.statements import PartitionDefinitionExpression
from ....suggestion.definitions import (
    PartitionOperation,
    PartitionProperty,
    PartitionStrategy,
    SuggestionAnswerStatus,
    SuggestionValueState,
    partition_property_reports,
)
from ..expression.query_parts.partition import (
    MySQLPartitionMaxValue,
    MySQLSubpartitionStrategy,
)

if TYPE_CHECKING:  # pragma: no cover
    from ....expression.statements import PartitionByClause

__all__ = [
    "MySQLPartitionSuggestionBase",
    "_named_partition_suggestion",
    "_no_action",
    "_refused",
    "_valued",
]

# Boundary-comparison helpers live here so the suggestion mixins stay
# self-contained: with the partition-maintenance protocol retired, this layer
# is the single source for how MySQL performs each partition operation.
_MAXVALUE = object()


def _upper_bound_value(definition: "PartitionDefinitionExpression") -> Any:
    if definition.less_than is None:
        return None
    first = definition.less_than[0]
    if isinstance(first, MySQLPartitionMaxValue):
        return _MAXVALUE
    return getattr(first, "value", first)


def _comparable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, Decimal):
        return value
    if isinstance(value, str):
        text = value.strip()
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            pass
        try:
            return datetime.combine(date.fromisoformat(text), time.min)
        except ValueError:
            return text
    if isinstance(value, (list, tuple)):
        return tuple(_comparable(item) for item in value)
    return value


def _compare(left: Any, right: Any) -> int:
    try:
        if left < right:
            return -1
        if left > right:
            return 1
        return 0
    except TypeError as error:
        raise ValueError(
            f"partition bound value {left!r} is not comparable to {right!r}"
        ) from error


# The strategy words this backend spells, grouped by the request shape each
# family takes. The members -- not free strings -- are the vocabulary: a
# str-Enum member equals and hashes as the word it carries, so a clause or an
# artifact still speaking the historical word lands in the same group.
_RANGE = frozenset({PartitionStrategy.RANGE, PartitionStrategy.RANGE_COLUMNS})
_LIST = frozenset({PartitionStrategy.LIST, PartitionStrategy.LIST_COLUMNS})
_HASH = frozenset({PartitionStrategy.HASH, PartitionStrategy.LINEAR_HASH})
_KEY = frozenset({PartitionStrategy.KEY, PartitionStrategy.LINEAR_KEY})
_LINEAR = frozenset({PartitionStrategy.LINEAR_HASH, PartitionStrategy.LINEAR_KEY})
_ALL_STRATEGIES = _RANGE | _LIST | _HASH | _KEY

#: The subpartition words MySQL spells: HASH/KEY and their LINEAR variants.
#: ``SUBPARTITION BY RANGE``/``LIST`` is not one of them, and a request that
#: asks for one is refused by name rather than silently downgraded.
_SUBPARTITION_STRATEGIES = frozenset(member.value for member in MySQLSubpartitionStrategy)


def _get(plan: Any, name: str, default: Any = None) -> Any:
    """Read one field from a mapping-shaped or attribute-shaped plan."""
    if plan is None:
        return default
    if isinstance(plan, Mapping):
        return plan.get(name, default)
    return getattr(plan, name, default)


def _word(strategy: "PartitionByClause") -> str:
    """Normalise a strategy (clause node, ``PartitionStrategy`` member or word).

    ``.method`` (what the formatters read). A ``PartitionStrategy`` member
    instead carries ``.value``; accepting the member and the word it spells
    keeps an artifact round-tripping without carrying an enum object.
    """
    value = getattr(strategy, "word", None)
    if value is None:
        value = getattr(strategy, "method", None)
    if value is None:
        value = getattr(strategy, "value", strategy)
    return str(value).strip().upper()


def _valued(request, suggestion_class, operations, honoured=()):
    """Build one operation's satisfied, valued answer."""
    return suggestion_class(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.VALUED,
        operations=tuple(operations),
        property_reports=partition_property_reports(request.requested, honoured),
    )


def _no_action(request, suggestion_class, honoured=(), reasons=None):
    """Build a satisfied answer for which no statement is necessary."""
    return suggestion_class(
        status=SuggestionAnswerStatus.SATISFIED,
        state=SuggestionValueState.ABSENT,
        property_reports=partition_property_reports(request.requested, honoured, reasons),
    )


def _refused(request, suggestion_class, alternatives=None, honoured=(), reasons=None):
    """Build an absent refusal whose alternatives are partition operations.

    Omitting ``alternatives`` means "ask for this operation again with the
    missing or corrected input". Callers use an explicit tuple when MySQL offers
    a different operation for the same intent.
    """
    if alternatives is None:
        alternatives = (request.operation,)
    report_reasons = {
        name: "MySQL cannot honour this property for the requested operation"
        for name in request.requested
    }
    report_reasons.update(reasons or {})
    return suggestion_class(
        status=SuggestionAnswerStatus.REFUSED,
        state=SuggestionValueState.ABSENT,
        alternatives=tuple(alternatives),
        property_reports=partition_property_reports(request.requested, honoured, report_reasons),
    )


class MySQLPartitionSuggestionBase:
    """Plan-reading helpers shared by MySQL's per-operation suggestion mixins.

    The base adds no protocol method of its own. Each operation's method lives
    in its own module and returns that operation's core value class.
    """

    def _suggestion_table(self, plan: Any) -> Optional[Table]:
        target = _get(plan, "table")
        if isinstance(target, Table):
            return target
        if isinstance(target, str) and target.strip():
            return Table(self, target)
        return None

    def _partition_names(self, request: Any) -> Optional[List[str]]:
        """Return explicit names, falling back to a single source name."""
        raw = request.names or None
        if raw is None:
            raw = [request.source] if request.source else None
        return [str(name) for name in raw] if raw else None

    @staticmethod
    def _one_target(value: Any) -> Any:
        """Unwrap the one table carried by an exchange/attach target tuple."""
        if value is None:
            return None
        if isinstance(value, (list, tuple)):
            return value[0] if len(value) == 1 else value
        return value

    def _suggestion_definitions(
        self, plan: Any, name: str = "definitions"
    ) -> Optional[List[PartitionDefinitionExpression]]:
        raw = _get(plan, name)
        if raw is None:
            return None
        values = list(raw)
        if not values or not all(
            isinstance(value, PartitionDefinitionExpression) for value in values
        ):
            return None
        return values

    def _suggestion_keys(self, plan: Any) -> Optional[List[BaseExpression]]:
        raw = _get(plan, "keys")
        if raw is None:
            return None
        keys: List[BaseExpression] = []
        for key in raw:
            if isinstance(key, BaseExpression):
                keys.append(key)
            elif isinstance(key, str) and key.strip():
                keys.append(Column(self, key))
            else:
                return None
        return keys or None


def _named_partition_suggestion(
    dialect,
    request,
    suggestion_class,
    expression_class,
    capable,
    label,
    alternatives=None,
):
    """Answer the shared ``ALTER TABLE ... <label> PARTITION`` request shape."""
    table = dialect._suggestion_table(request)
    if table is None:
        reason = "no target table was named in the request"
        return _refused(
            request,
            suggestion_class,
            alternatives=alternatives,
            reasons={
                PartitionProperty.TABLE: reason,
                PartitionProperty.NAMES: (
                    "names were not evaluated because the target table is missing"
                ),
            },
        )
    names = dialect._partition_names(request)
    if names is None:
        return _no_action(
            request,
            suggestion_class,
            honoured=(PartitionProperty.TABLE,),
            reasons={PartitionProperty.NAMES: "no partition names were supplied"},
        )
    if not capable:
        reason = f"this server does not support {label} PARTITION"
        return _refused(
            request,
            suggestion_class,
            alternatives=alternatives or (PartitionOperation.REBUILD,),
            honoured=(PartitionProperty.TABLE, PartitionProperty.NAMES),
            reasons={PartitionProperty.NAMES: reason},
        )
    return _valued(
        request,
        suggestion_class,
        (expression_class(dialect, table, names),),
        honoured=(PartitionProperty.TABLE, PartitionProperty.NAMES),
    )
