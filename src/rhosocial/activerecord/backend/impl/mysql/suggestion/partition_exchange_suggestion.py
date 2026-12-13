# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_exchange_suggestion.py
"""MySQL's ``exchange`` partition suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionExchangeRequest,
    PartitionExchangeSuggestion,
    PartitionOperation,
    PartitionProperty,
)
from ..expression.query_parts.partition import MySQLExchangePartitionExpression
from ._common import (
    MySQLPartitionSuggestionBase,
    _no_action,
    _refused,
    _valued,
)

__all__ = ["MySQLPartitionExchangeSuggestionMixin"]


class MySQLPartitionExchangeSuggestionMixin(MySQLPartitionSuggestionBase):
    """Exchange one partition with a standalone table."""

    def suggest_partition_exchange(
        self, request: PartitionExchangeRequest
    ) -> PartitionExchangeSuggestion:
        table = self._suggestion_table(request.table)
        target = self._suggestion_table(self._one_target(request.target))
        if table is None or target is None:
            honoured = []
            reasons = {}
            if table is None:
                reasons[PartitionProperty.TABLE] = "no partitioned table was named"
            else:
                honoured.append(PartitionProperty.TABLE)
            if target is None:
                reasons[PartitionProperty.TARGET] = "no standalone table was named"
            else:
                honoured.append(PartitionProperty.TARGET)
            return _refused(
                request,
                PartitionExchangeSuggestion,
                honoured=honoured,
                reasons=reasons,
            )
        names = self._partition_names(request)
        if names is None:
            return _no_action(
                request,
                PartitionExchangeSuggestion,
                honoured=(PartitionProperty.TABLE, PartitionProperty.TARGET),
                reasons={PartitionProperty.NAMES: "no partition name was supplied"},
            )
        honoured = (
            PartitionProperty.TABLE,
            PartitionProperty.TARGET,
            PartitionProperty.NAMES,
        )
        if len(names) != 1:
            return _refused(
                request,
                PartitionExchangeSuggestion,
                honoured=honoured[:2],
                reasons={PartitionProperty.NAMES: "EXCHANGE PARTITION names exactly one partition"},
            )
        if not self.supports_exchange_partition():
            return _refused(
                request,
                PartitionExchangeSuggestion,
                alternatives=(PartitionOperation.DETACH, PartitionOperation.ATTACH),
                honoured=honoured,
                reasons={
                    PartitionProperty.NAMES: "this server does not support EXCHANGE PARTITION"
                },
            )
        if request.validation and not self.supports_exchange_partition_with_validation():
            return _refused(
                request,
                PartitionExchangeSuggestion,
                alternatives=(PartitionOperation.EXCHANGE,),
                honoured=honoured,
                reasons={
                    PartitionProperty.VALIDATION: (
                        "this server cannot exchange with explicit validation"
                    )
                },
            )
        if (
            request.validation is False
            and not self.supports_exchange_partition_without_validation()
        ):
            return _refused(
                request,
                PartitionExchangeSuggestion,
                alternatives=(PartitionOperation.EXCHANGE,),
                honoured=honoured,
                reasons={
                    PartitionProperty.VALIDATION: (
                        "this server cannot exchange without explicit validation"
                    )
                },
            )
        operation = MySQLExchangePartitionExpression(
            self,
            table,
            names[0],
            target,
            with_validation=request.validation is True,
            without_validation=request.validation is False,
        )
        return _valued(
            request,
            PartitionExchangeSuggestion,
            (operation,),
            honoured=honoured + (PartitionProperty.VALIDATION,),
        )
