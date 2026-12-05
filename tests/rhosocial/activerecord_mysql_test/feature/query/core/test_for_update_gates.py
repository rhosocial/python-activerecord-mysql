# tests/rhosocial/activerecord_mysql_test/feature/query/core/test_for_update_gates.py
"""MySQL refuses FOR UPDATE modifiers the server cannot express.

MySQL's ``FOR UPDATE OF`` names tables, not columns, and ``NOWAIT`` arrived in
8.0.  Both checks run when the clause is requested, before any SQL is built or
sent, so the caller still holds the choice at that point.
"""

from typing import ClassVar

import pytest
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.base import FieldProxy
from rhosocial.activerecord.field import IntegerPKMixin
from rhosocial.activerecord.model import ActiveRecord

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


class GateRecord(IntegerPKMixin, ActiveRecord):
    @classmethod
    def table_name(cls) -> str:
        return "lock_gate_record"

    c: ClassVar[FieldProxy] = FieldProxy()

    name: str


def _configured_model(database_config):
    scenario, config, _name = database_config
    GateRecord.configure(config, scenario.backend_class)
    backend = GateRecord.backend()
    assert backend.dialect.supports_for_update() is True
    return backend


def test_of_columns_is_refused_before_rendering(database_config):
    backend = _configured_model(database_config)
    try:
        with pytest.raises(UnsupportedFeatureError, match="OF"):
            GateRecord.query().for_update(of_columns=[GateRecord.c.name])
    finally:
        backend.disconnect()


@pytest.mark.parametrize("version", [(5, 6, 0), (5, 7, 0)])
def test_nowait_is_refused_on_a_legacy_dialect(database_config, monkeypatch, version):
    backend = _configured_model(database_config)
    try:
        monkeypatch.setattr(backend, "_dialect", MySQLDialect(version=version))
        assert backend.dialect.supports_for_update() is True
        assert backend.dialect.supports_for_update_nowait() is False
        with pytest.raises(UnsupportedFeatureError, match="NOWAIT"):
            GateRecord.query().for_update(nowait=True)
    finally:
        backend.disconnect()
