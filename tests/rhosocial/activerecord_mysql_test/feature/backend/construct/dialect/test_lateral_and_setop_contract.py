# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/dialect/test_lateral_and_setop_contract.py
"""MySQL: LATERAL as a plain source, and compound clauses placed where MySQL puts them.

``supports_lateral_join`` is version-gated at 8.0.14; the lateral node is a
plain row source, so it renders ``LATERAL (...) AS alias`` and the join around
it is carried by the join clause.

The set-operation half pins three answers:

* a trailing ``ORDER BY`` / ``LIMIT`` applies to the combined result and is
  advertised;
* a locking clause is **not** a compound-query clause (MySQL refuses it for a
  query that takes part in a ``UNION``) and is refused by name;
* parenthesised query expressions arrived with MySQL 8.0.22, so a branch carrying
  its own trailing clause is wrapped on 8.0.22+ and refused below that.
"""
import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    Column,
    ForUpdateClause,
    LimitOffsetClause,
    OrderByClause,
    QueryStatement,
    SetOperationStatement,
    Subquery,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts import JoinClause, JoinType
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression.sources.query_sources import (
    LateralExpression,
    SetOperation,
)
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


@pytest.fixture
def dialect() -> MySQLDialect:
    return MySQLDialect((8, 0, 31))


def _arm(dialect, table="a", **clauses):
    return QueryStatement(dialect, select=[Column(dialect, "id")], from_=table, **clauses)


def test_lateral_probe_is_version_gated():
    assert MySQLDialect((8, 0, 13)).supports_lateral_join() is False
    assert MySQLDialect((8, 0, 14)).supports_lateral_join() is True


def test_lateral_below_8_0_14_is_refused():
    dialect = MySQLDialect((8, 0, 13))
    lateral = LateralExpression(dialect, Subquery(dialect, "SELECT 1"), alias="w")

    with pytest.raises(UnsupportedFeatureError, match="LATERAL"):
        lateral.to_sql()


def test_lateral_renders_as_a_plain_source(dialect):
    lateral = LateralExpression(
        dialect, Subquery(dialect, "SELECT item_id FROM order_items"), alias="items"
    )

    sql, params = lateral.to_sql()

    assert sql == "LATERAL (SELECT item_id FROM order_items) AS `items`"
    assert params == ()


def test_lateral_joined_with_cross_join(dialect):
    lateral = LateralExpression(
        dialect, Subquery(dialect, "SELECT item_id FROM order_items"), alias="items"
    )
    join = JoinClause(
        dialect,
        left_table=NamedRelationRef(dialect, Table(dialect, "orders")),
        right_table=lateral,
        join_type=JoinType.CROSS,
    )

    sql, params = join.to_sql()

    assert sql == (
        "`orders` CROSS JOIN LATERAL "
        "(SELECT item_id FROM order_items) AS `items`"
    )
    assert params == ()


def test_lateral_sole_from_source_is_refused(dialect):
    lateral = LateralExpression(dialect, Subquery(dialect, "SELECT 1"), alias="w")
    query = QueryStatement(dialect, select=[Column(dialect, "id")], from_=lateral)

    with pytest.raises(ValueError, match="LATERAL"):
        query.to_sql()


def test_for_update_on_a_compound_is_refused(dialect):
    left = _arm(dialect, "a", for_update=ForUpdateClause(dialect))
    right = _arm(dialect, "b")

    assert dialect.supports_set_operation_for_update() is False
    with pytest.raises(ValueError, match=r"arm 0.*FOR UPDATE"):
        SetOperationStatement(dialect, op="union_all", parts=[left, right]).to_sql()


@pytest.mark.parametrize(
    "version, parenthesised",
    [((8, 0, 21), False), ((8, 0, 22), True), ((8, 4, 0), True)],
)
def test_parenthesised_arms_follow_8_0_22(version, parenthesised):
    assert MySQLDialect(version).supports_set_operation_parenthesized_arms() is parenthesised


def test_arm_order_by_is_wrapped_on_8_0_22(dialect):
    left = _arm(dialect, "a", order_by=OrderByClause(dialect, [Column(dialect, "id")]))
    right = _arm(dialect, "b")

    sql, _ = SetOperationStatement(dialect, op="union_all", parts=[left, right]).to_sql()

    assert sql == (
        "(SELECT `id` FROM `a` ORDER BY `id`) UNION ALL SELECT `id` FROM `b`"
    )


def test_arm_order_by_is_refused_below_8_0_22():
    dialect = MySQLDialect((8, 0, 21))
    left = _arm(dialect, "a", order_by=OrderByClause(dialect, [Column(dialect, "id")]))
    right = _arm(dialect, "b")

    with pytest.raises(ValueError, match=r"arm 0.*ORDER BY"):
        SetOperationStatement(dialect, op="union_all", parts=[left, right]).to_sql()


def test_trailing_order_by_and_limit_follow_the_compound(dialect):
    node = SetOperationStatement(
        dialect,
        op="union_all",
        parts=[_arm(dialect, "a"), _arm(dialect, "b")],
        order_by=OrderByClause(dialect, [(Column(dialect, "id"), "DESC")]),
        limit_offset=LimitOffsetClause(dialect, limit=5),
    )

    sql, params = node.to_sql()

    assert sql.endswith("ORDER BY `id` DESC LIMIT %s")
    assert params == (5,)


def test_binary_and_statement_shapes_agree(dialect):
    left = _arm(dialect, "a")
    right = _arm(dialect, "b")

    binary_sql, _ = SetOperation(dialect, op="intersect", left=left, right=right).to_sql()
    statement_sql, _ = SetOperationStatement(
        dialect, op="intersect", parts=[left, right]
    ).to_sql()

    assert binary_sql == statement_sql
    assert " INTERSECT " in binary_sql
