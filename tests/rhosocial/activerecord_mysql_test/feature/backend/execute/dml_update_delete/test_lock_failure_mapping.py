# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/dml_update_delete/test_lock_failure_mapping.py
"""Live MySQL lock-acquisition failures keep their concurrency semantics.

InnoDB reports a failed row-lock acquisition under the generic driver
``DatabaseError`` class, so the backend cannot classify it by exception class
alone. These tests provoke the failures on a real server and assert the
native error code and the semantic error the backend maps it to:

* ``1205`` -- a ``FOR UPDATE`` that exceeded ``innodb_lock_wait_timeout``.
* ``3572`` -- a ``FOR UPDATE NOWAIT`` refused because the row is locked.

They also drive the same failure through ActiveRecord's delete path: a lock
timeout during the frozen-snapshot pre-read must raise ``LockError`` rather
than report the row as already gone.
"""

from typing import ClassVar, Optional

try:
    from typing import Annotated
except ImportError:  # Python 3.8
    from typing_extensions import Annotated

import pytest
from rhosocial.activerecord.backend.errors import LockError
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.suggestion import (
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpLock,
    FollowUpReadPlan,
    FollowUpTiming,
    ReturningColumns,
    ReturningConsistency,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    ReturningValueType,
)
from rhosocial.activerecord.base.field_proxy import FieldProxy
from rhosocial.activerecord.base.fields import UseSqlType
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord

from rhosocial.activerecord.backend.impl.mysql.backend import MySQLBackend
from rhosocial.activerecord.backend.impl.mysql.config import MySQLConnectionConfig

TABLE = "lock_failure_probe"
ROW_ID = 1


class LockFailureProbe(IntegerPKMixin, ActiveRecord):
    """A row the second connection holds while the first one tries to lock it."""

    @classmethod
    def table_name(cls):
        return TABLE

    c: ClassVar[FieldProxy] = FieldProxy()

    id: Annotated[Optional[int], UseSqlType(IntegerType())] = None
    name: Annotated[str, UseSqlType(VarCharType(length=100))]


def _lock_probe_plan() -> DMLReturningSuggestion:
    """A plan whose snapshot pre-read takes the row lock the delete needs."""
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
        follow_up=FollowUpReadPlan(
            timing=FollowUpTiming.BEFORE_WRITE,
            key_source=FollowUpKeySource.PRIMARY_KEY,
            columns=ReturningColumns.ANY,
            scope=ReturningScope.SINGLE,
            consistency=ReturningConsistency.SAME_TRANSACTION,
            lock=FollowUpLock.ROW,
        ),
    )


def _hold_row(backend, row_id=ROW_ID):
    """Hold a probe row on *backend* until the surrounding transaction ends."""
    backend.execute(f"SELECT id FROM {TABLE} WHERE id = %s FOR UPDATE", (row_id,))


def _short_lock_timeout(backend):
    """Make the connection fail a blocked row lock in about a second."""
    backend.execute("SET SESSION innodb_lock_wait_timeout = 1")


def _insert_row(backend):
    backend.execute(f"INSERT INTO {TABLE} (id, name) VALUES (%s, %s)", (ROW_ID, "held"))


@pytest.fixture(name="lock_table")
def lock_table(mysql_backend):
    """A single InnoDB row that a transaction can lock."""
    mysql_backend.execute(f"DROP TABLE IF EXISTS {TABLE}")
    mysql_backend.execute(
        f"CREATE TABLE {TABLE} ("
        "id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(100) NOT NULL"
        ") ENGINE=InnoDB"
    )
    yield TABLE
    mysql_backend.execute(f"DROP TABLE IF EXISTS {TABLE}")


class TestLockAcquisitionMapping:
    """Native InnoDB lock errors map to ``LockError`` on a real server."""

    def test_for_update_wait_timeout_maps_to_lock_error(
        self, mysql_backend, mysql_control_backend, lock_table
    ):
        """Error 1205, not a generic database error."""
        _insert_row(mysql_backend)
        with mysql_backend.transaction():
            _hold_row(mysql_backend)
            _short_lock_timeout(mysql_control_backend)
            with pytest.raises(LockError) as info:
                with mysql_control_backend.transaction():
                    _hold_row(mysql_control_backend)

        assert info.value.driver_code == 1205
        assert info.value.transient is True

    def test_for_update_nowait_maps_to_lock_error(
        self, mysql_backend, mysql_control_backend, lock_table
    ):
        """Error 3572 is a lock refusal, not ``RecordNotFound`` or an empty result."""
        if not mysql_backend.dialect.supports_for_update_nowait():
            pytest.skip("this server has no FOR UPDATE NOWAIT")

        _insert_row(mysql_backend)
        with mysql_backend.transaction():
            _hold_row(mysql_backend)
            with pytest.raises(LockError) as info:
                with mysql_control_backend.transaction():
                    mysql_control_backend.execute(
                        f"SELECT id FROM {TABLE} WHERE id = %s FOR UPDATE NOWAIT", (ROW_ID,)
                    )

        assert info.value.driver_code == 3572
        assert info.value.transient is True


class TestDeleteLockFailure:
    """A lock failure inside the delete pre-read is not a successful delete."""

    def test_snapshot_pre_read_lock_timeout_raises_and_keeps_the_row(
        self, mysql_backend, monkeypatch, lock_table
    ):
        config = mysql_backend.config
        assert isinstance(config, MySQLConnectionConfig)
        LockFailureProbe.configure(config, MySQLBackend)
        backend = LockFailureProbe.backend()
        try:
            row = LockFailureProbe(name="held")
            row.save()
            row_id = row.id
            assert row_id is not None

            # The stub is installed on the dialect class: replacing the instance
            # would miss a dialect the delete path rebuilds per access.
            monkeypatch.setattr(
                type(backend.dialect),
                "suggest_dml_returning",
                lambda self, request: _lock_probe_plan(),
            )

            _short_lock_timeout(backend)
            with pytest.raises(LockError) as info:
                with mysql_backend.transaction():
                    _hold_row(mysql_backend, row_id)
                    row.delete(keep_snapshot=True)

            assert info.value.driver_code == 1205
            # A failed delete must not look like "the row was already gone".
            assert row.deleted_snapshot is None
            assert row.id == row_id
            assert LockFailureProbe.find_one(row_id) is not None
        finally:
            backend.disconnect()
