# src/rhosocial/activerecord/backend/impl/mysql/suggestion/batch_limits_suggestion.py
"""MySQL's batch dimensions: none that can be stated statically.

MySQL puts no static cap on the rows or bound values one statement may carry.
The real ceiling is ``max_allowed_packet``, a runtime server setting that each
session inherits and that differs per server configuration; the driver does not
split a statement client-side, so an oversized packet is refused as a whole.

Probed on MySQL 8.0.46 (default ``max_allowed_packet`` = 64 MiB): with the
setting lowered to 1 MiB, a 2,000-row insert carrying about 1.8 MB was refused
while the same 2,000 rows carrying about 52 KB succeeded; at 16 MiB the ~1.8 MB
case passed and an ~18 MB case was refused with ``ER_NET_PACKET_TOO_LARGE``
(1153); at 64 MiB that ~18 MB case passed, and 100,000 rows (200,000 bound
values, about 2.6 MB) passed too. One 1 MiB probe surfaced the refusal as a
lost connection (2013) instead of 1153, because the server drops a connection
whose packet it cannot read; either way the whole statement is refused, never
split by the driver. The boundary moved with the server setting, not with the
row count.

A row or parameter count derived from any one configuration would therefore be
wrong elsewhere -- and would silently shrink batches on a server configured for
more. The honest answer is no static limit: the caller's batch size stands, and
an oversized packet is reported by the server as it is. When the request
supplies a formatted length, the answer explicitly refuses with the two real
ways out (send a smaller batch, or raise the packet setting).
"""

from rhosocial.activerecord.backend.suggestion.definitions.batch_limits import (
    BatchLimitStrategy,
    BatchLimitsRequest,
    BatchLimitsSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_BATCH_LIMITS_REQUEST = BatchLimitsRequest()


class MySQLBatchLimitsSuggestionMixin:
    """Answer that MySQL has no static per-statement batch limit."""

    def suggest_batch_limits(
        self, request: BatchLimitsRequest = _DEFAULT_BATCH_LIMITS_REQUEST
    ) -> BatchLimitsSuggestion:
        """Report no static dimension, or refuse a packet-size question.

        ``max_allowed_packet`` is a runtime setting, so a request that declares
        a formatted SQL length is answered with a refusal naming the strategies
        that really exist, rather than a number no server would agree with.
        """
        if request.sql_length is not None:
            return BatchLimitsSuggestion(
                status=SuggestionAnswerStatus.REFUSED,
                state=SuggestionValueState.ABSENT,
                alternatives=(
                    BatchLimitStrategy.SMALLER_BATCH,
                    BatchLimitStrategy.RAISE_PACKET_SETTING,
                ),
                reason=(
                    "max_allowed_packet is a runtime server setting; the server "
                    "accepts or refuses the whole statement, so no static SQL "
                    "length can be declared"
                ),
                property_reports=suggestion_property_reports(
                    [property_.value for property_ in request.requested],
                    [],
                    {
                        "max_rows": "MySQL has no static row-count limit",
                        "max_parameters": "MySQL has no static bound-parameter limit",
                        "max_sql_length": (
                            "the packet ceiling is a runtime setting, not a static fact"
                        ),
                        "default_rows": "MySQL suggests no default batch size",
                        "rows_per_statement": (
                            "no static dimension bounds the planned statement"
                        ),
                    },
                ),
            )
        return BatchLimitsSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSENT,
            reason=(
                "MySQL has no static batch dimension: max_allowed_packet is a "
                "runtime setting, so the caller's batch size stands"
            ),
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [],
                {
                    "max_rows": "MySQL has no static row-count limit",
                    "max_parameters": "MySQL has no static bound-parameter limit",
                    "max_sql_length": "MySQL has no static SQL-length limit",
                    "default_rows": "MySQL suggests no default batch size",
                    "rows_per_statement": "no static dimension bounds the planned statement",
                },
            ),
        )


__all__ = ["MySQLBatchLimitsSuggestionMixin"]
