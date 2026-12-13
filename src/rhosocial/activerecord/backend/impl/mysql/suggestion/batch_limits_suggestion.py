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
an oversized packet is reported by the server as it is.
"""

from ....suggestion import BatchLimitsSuggestion


class MySQLBatchLimitsSuggestionMixin:
    """Answer that MySQL has no static per-statement batch limit."""

    def suggest_batch_limits(self) -> BatchLimitsSuggestion:
        return BatchLimitsSuggestion()


__all__ = ["MySQLBatchLimitsSuggestionMixin"]
