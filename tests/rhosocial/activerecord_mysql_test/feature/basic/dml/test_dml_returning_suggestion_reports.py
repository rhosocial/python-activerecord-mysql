# tests/rhosocial/activerecord_mysql_test/feature/basic/dml/test_dml_returning_suggestion_reports.py
"""MySQL's insert-return answers report every requested property."""

from rhosocial.activerecord.backend.suggestion.definitions import (
    DMLOperation,
    DMLReturningFallback,
    DMLReturningRequest,
    FollowUpKeySource,
    ObjectKind,
    PrimaryKeyShape,
    ReturningMechanism,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

_REQUESTED = ("object_kind", "primary_key", "natural_key", "caller_key", "bulk", "operation")

_INTEGER_PK = PrimaryKeyShape(columns=("id",), integer=True, database_generated=True)
_STRING_PK = PrimaryKeyShape(columns=("code",), integer=False, database_generated=False)


def _request(**overrides):
    values = {
        "object_kind": ObjectKind.TABLE,
        "primary_key": _INTEGER_PK,
        "natural_key": False,
        "caller_key": False,
        "bulk": False,
        "operation": DMLOperation.INSERT,
    }
    values.update(overrides)
    return DMLReturningRequest(**values)


def _assert_reports(plan):
    assert {report.name for report in plan.property_reports} == set(_REQUESTED)
    for report in plan.property_reports:
        assert report.honoured or report.reason
        assert not report.honoured or not report.reason


def test_a_view_reports_only_the_kind_it_refused():
    plan = MySQLDialect((8, 0, 0)).suggest_dml_returning(_request(object_kind=ObjectKind.VIEW))

    _assert_reports(plan)
    assert plan.state == "absent"
    assert plan.reason
    # The kind, not the words: the words survive in the reason.
    assert plan.alternatives == (DMLReturningFallback.WRITABLE_OBJECT,)
    assert "underlying table" in plan.reason
    assert [report.name for report in plan.property_reports if report.honoured] == ["object_kind"]


def test_a_keyless_insert_explains_why_nothing_comes_back():
    plan = MySQLDialect((8, 0, 0)).suggest_dml_returning(_request(primary_key=None))

    _assert_reports(plan)
    assert plan.mechanism is ReturningMechanism.NONE
    assert plan.state == "absent"
    assert plan.reason
    assert plan.alternatives == (
        DMLReturningFallback.SUPPLY_KEY,
        DMLReturningFallback.FOLLOW_UP_READ,
    )
    # The routes the two kinds name keep their prose in the reason.
    assert "LAST_INSERT_ID" in plan.reason
    assert "follow-up SELECT" in plan.reason


def test_valued_answers_carry_all_six_reports():
    dialect = MySQLDialect((8, 0, 0))

    identity = dialect.suggest_dml_returning(_request())
    assert identity.mechanism is ReturningMechanism.IMMEDIATE
    assert identity.state == "valued"
    _assert_reports(identity)

    follow_up = dialect.suggest_dml_returning(_request(primary_key=_STRING_PK, caller_key=True))
    assert follow_up.mechanism is ReturningMechanism.FOLLOW_UP
    assert follow_up.state == "valued"
    assert follow_up.follow_up is not None
    assert follow_up.follow_up.key_source is FollowUpKeySource.PRIMARY_KEY
    _assert_reports(follow_up)
