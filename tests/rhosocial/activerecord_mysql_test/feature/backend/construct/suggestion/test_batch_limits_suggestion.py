# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_batch_limits_suggestion.py
"""MySQL declares no static batch ceiling.

The only real ceiling is ``max_allowed_packet``, a runtime server setting that
each session inherits and that differs per configuration, so a fixed row or
parameter count would be honest nowhere but the server it was measured on.
Observed on 8.0.46: with the setting at 1 MiB, 2,000 rows carrying ~1.8 MB
were refused while 2,000 rows carrying ~52 KB passed; at 16 MiB an ~18 MB
statement was refused while the ~1.8 MB one passed; at 64 MiB the ~18 MB
statement passed and 100,000 rows (200,000 bound values) passed too -- the
boundary followed the setting, not the row count. The dialect therefore answers
an all-``None`` value and the row accessor answers ``None``, leaving the
caller's batch size intact.
"""

import pytest
from rhosocial.activerecord.backend.suggestion import BatchLimitsSuggestion
from rhosocial.activerecord.backend.suggestion.protocols import (
    BatchLimitsSuggestionSupport,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


@pytest.fixture(params=[(5, 7, 0), (8, 0, 0), (8, 4, 0), (9, 7, 0)])
def dialect(request):
    return MySQLDialect(request.param)


def test_dialect_declares_no_static_limit(dialect):
    """The answer is the empty value: no static row or parameter ceiling."""
    assert isinstance(dialect, BatchLimitsSuggestionSupport)
    limits = dialect.suggest_batch_limits()
    assert isinstance(limits, BatchLimitsSuggestion)
    assert limits.status.value == "satisfied"
    assert limits.state.value == "absent"
    assert limits.max_rows is None
    assert limits.max_parameters is None
    assert limits.max_sql_length is None
    assert limits.default_rows is None
    assert limits.rows_per_statement is None


def test_a_declared_sql_length_is_refused_with_real_strategies(dialect):
    """A packet-size question has no static answer, but it has real alternatives."""
    from rhosocial.activerecord.backend.suggestion import (
        BatchLimitStrategy,
        BatchLimitsRequest,
    )

    limits = dialect.suggest_batch_limits(BatchLimitsRequest(sql_length=1024))
    assert limits.status.value == "refused"
    assert limits.state.value == "absent"
    assert BatchLimitStrategy.SMALLER_BATCH in limits.alternatives
    assert BatchLimitStrategy.RAISE_PACKET_SETTING in limits.alternatives
    assert limits.reason


def test_row_accessor_reports_no_cap(dialect):
    """``rows_per_batch`` answers ``None`` for any row width: nothing is capped."""
    assert dialect.suggest_batch_limits().rows_per_batch(0) is None
    assert dialect.suggest_batch_limits().rows_per_batch(3) is None
    assert dialect.suggest_batch_limits().rows_per_batch(1000) is None
