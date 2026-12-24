# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/expression/test_index_hint_expressions.py
"""MySQL's old-style index hints, constructed and rendered without a database.

The grammar under test is ``tbl_name [[AS] alias] [index_hint_list]`` with
``USE|FORCE|IGNORE {INDEX|KEY} [FOR {JOIN|ORDER BY|GROUP BY}] (index_list)``
(MySQL 8.4 Reference Manual §10.9.4). Every test here binds a
``MySQLDialect`` instance and reads the SQL it renders; no server is involved.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import NumericColumn, QueryStatement
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.predicates import ComparisonPredicate
from rhosocial.activerecord.backend.expression.query_parts import (
    JoinClause,
    JoinType,
    PartitionSelection,
)
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression import (
    MySQLIndexHint,
    MySQLIndexHintAction,
    MySQLIndexHintScope,
    MySQLIndexHintedRelationRef,
)
from rhosocial.activerecord.backend.impl.mysql.expression_registry import (
    MYSQL_EXPRESSION_REGISTRY,
)
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


@pytest.fixture
def dialect() -> MySQLDialect:
    return MySQLDialect()


class IndexHintCase:
    """The one hint most of these tests use, spelled once."""

    @staticmethod
    def use_join(*indexes: str) -> MySQLIndexHint:
        """One ``USE INDEX FOR JOIN`` hint, spelled the long way on purpose."""
        return MySQLIndexHint(
            action=MySQLIndexHintAction.USE,
            scope=MySQLIndexHintScope.JOIN,
            indexes=indexes,
        )


class TestIndexHintRendering(IndexHintCase):
    """The SQL each hint form produces, appended to a table reference."""

    def test_no_alias(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect, Table(dialect, "t"), index_hints=[self.use_join("i_a")]
        )
        assert ref.to_sql() == ("`t` USE INDEX FOR JOIN (`i_a`)", ())

    def test_alias_precedes_hint(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            alias="x",
            index_hints=[self.use_join("i_a")],
        )
        sql, params = ref.to_sql()
        assert sql == "`t` AS `x` USE INDEX FOR JOIN (`i_a`)"
        assert params == ()

    def test_partition_then_alias_then_hint(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            partition=PartitionSelection(dialect, names=("p0",)),
            alias="x",
            index_hints=[self.use_join("i_a")],
        )
        assert ref.to_sql() == (
            "`t` PARTITION (`p0`) AS `x` USE INDEX FOR JOIN (`i_a`)",
            (),
        )

    def test_multiple_hints_are_space_separated(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            index_hints=[
                self.use_join("i_a"),
                MySQLIndexHint("USE", "ORDER BY", ("i_b",)),
            ],
        )
        sql, _ = ref.to_sql()
        assert sql == (
            "`t` USE INDEX FOR JOIN (`i_a`) USE INDEX FOR ORDER BY (`i_b`)"
        )
        # The grammar repeats the action for each hint; a comma would be read
        # as the start of the index list, not as another hint.
        assert " (`i_a`), " not in sql

    def test_primary_key_is_unquoted(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            index_hints=[MySQLIndexHint("FORCE", "GROUP BY", primary_key=True)],
        )
        sql, _ = ref.to_sql()
        assert sql == "`t` FORCE INDEX FOR GROUP BY (PRIMARY)"
        assert "`PRIMARY`" not in sql

    def test_primary_key_then_named_indexes(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            index_hints=[
                MySQLIndexHint(
                    "USE", "JOIN", ("i_a", "i_b"), primary_key=True
                )
            ],
        )
        sql, _ = ref.to_sql()
        assert sql == "`t` USE INDEX FOR JOIN (PRIMARY, `i_a`, `i_b`)"

    def test_every_action_renders_its_word(self, dialect):
        rendered = {}
        for action in MySQLIndexHintAction:
            ref = MySQLIndexHintedRelationRef(
                dialect,
                Table(dialect, "t"),
                index_hints=[MySQLIndexHint(action, "JOIN", ("i_a",))],
            )
            rendered[action] = ref.to_sql()[0]
        assert rendered[MySQLIndexHintAction.USE] == (
            "`t` USE INDEX FOR JOIN (`i_a`)"
        )
        assert rendered[MySQLIndexHintAction.FORCE] == (
            "`t` FORCE INDEX FOR JOIN (`i_a`)"
        )
        assert rendered[MySQLIndexHintAction.IGNORE] == (
            "`t` IGNORE INDEX FOR JOIN (`i_a`)"
        )

    def test_every_scope_renders_its_words(self, dialect):
        rendered = {}
        for scope in MySQLIndexHintScope:
            ref = MySQLIndexHintedRelationRef(
                dialect,
                Table(dialect, "t"),
                index_hints=[MySQLIndexHint("USE", scope, ("i_a",))],
            )
            rendered[scope] = ref.to_sql()[0]
        assert rendered[MySQLIndexHintScope.JOIN] == (
            "`t` USE INDEX FOR JOIN (`i_a`)"
        )
        assert rendered[MySQLIndexHintScope.ORDER_BY] == (
            "`t` USE INDEX FOR ORDER BY (`i_a`)"
        )
        assert rendered[MySQLIndexHintScope.GROUP_BY] == (
            "`t` USE INDEX FOR GROUP BY (`i_a`)"
        )

    def test_the_words_are_accepted_from_strings(self, dialect):
        hint = MySQLIndexHint("force", "order by", ("i_a",))
        assert hint.action is MySQLIndexHintAction.FORCE
        assert hint.scope is MySQLIndexHintScope.ORDER_BY
        ref = MySQLIndexHintedRelationRef(
            dialect, Table(dialect, "t"), index_hints=[hint]
        )
        assert ref.to_sql() == ("`t` FORCE INDEX FOR ORDER BY (`i_a`)", ())

    def test_index_names_are_quoted_identifiers(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            index_hints=[self.use_join("i`a")],
        )
        sql, _ = ref.to_sql()
        assert sql == "`t` USE INDEX FOR JOIN (`i``a`)"

    def test_as_keeps_the_hints(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect, Table(dialect, "t"), index_hints=[self.use_join("i_a")]
        )
        aliased = ref.as_("x")
        assert aliased.index_hints == ref.index_hints
        assert aliased.to_sql() == ("`t` AS `x` USE INDEX FOR JOIN (`i_a`)", ())

    def test_for_every_scope_states_three_hints(self, dialect):
        hints = MySQLIndexHint.for_every_scope("use", ("i_a",))
        assert [hint.scope for hint in hints] == [
            MySQLIndexHintScope.JOIN,
            MySQLIndexHintScope.ORDER_BY,
            MySQLIndexHintScope.GROUP_BY,
        ]
        assert all(hint.action is MySQLIndexHintAction.USE for hint in hints)
        ref = MySQLIndexHintedRelationRef(
            dialect, Table(dialect, "t"), index_hints=list(hints)
        )
        sql, _ = ref.to_sql()
        assert sql == (
            "`t` USE INDEX FOR JOIN (`i_a`) USE INDEX FOR ORDER BY (`i_a`) "
            "USE INDEX FOR GROUP BY (`i_a`)"
        )


class TestIndexHintValidation(IndexHintCase):
    """Every malformed hint is refused at construction, naming the defect."""

    def test_unknown_action_is_refused(self):
        with pytest.raises(ValueError, match="USE"):
            MySQLIndexHint("KEEP", "JOIN", ("i_a",))

    def test_unknown_scope_is_refused(self):
        with pytest.raises(ValueError, match="ORDER BY"):
            MySQLIndexHint("USE", "WHERE", ("i_a",))

    def test_indexes_must_be_a_list_or_tuple(self):
        with pytest.raises(TypeError, match="list or tuple"):
            MySQLIndexHint("USE", "JOIN", {"i_a"})

    def test_a_bare_string_is_not_an_index_list(self):
        with pytest.raises(TypeError, match="not a single"):
            MySQLIndexHint("USE", "JOIN", "i_a")

    def test_an_index_name_must_be_a_string(self):
        with pytest.raises(TypeError, match="must be str"):
            MySQLIndexHint("USE", "JOIN", ("i_a", 7))

    def test_an_empty_index_name_is_refused(self):
        with pytest.raises(ValueError, match="non-empty"):
            MySQLIndexHint("USE", "JOIN", ("i_a", ""))

    def test_a_whitespace_index_name_is_refused(self):
        with pytest.raises(ValueError, match="whitespace"):
            MySQLIndexHint("USE", "JOIN", (" i_a",))

    def test_primary_as_a_name_is_refused(self):
        with pytest.raises(ValueError, match="primary_key=True"):
            MySQLIndexHint("USE", "JOIN", ("PRIMARY",))

    def test_primary_is_refused_in_any_case(self):
        with pytest.raises(ValueError, match="primary_key=True"):
            MySQLIndexHint("USE", "JOIN", ("primary",))

    def test_primary_key_must_be_a_bool(self):
        with pytest.raises(TypeError, match="bool"):
            MySQLIndexHint("USE", "JOIN", ("i_a",), primary_key=1)

    def test_an_empty_index_list_is_refused(self):
        with pytest.raises(ValueError, match="USE INDEX \\(\\)"):
            MySQLIndexHint("USE", "JOIN")

    def test_an_empty_index_list_with_primary_key_is_accepted(self):
        hint = MySQLIndexHint("USE", "JOIN", primary_key=True)
        assert hint.indexes == ()
        assert hint.primary_key is True

    def test_duplicate_index_names_are_allowed(self):
        hint = MySQLIndexHint("USE", "JOIN", ("i_a", "i_a"))
        assert hint.indexes == ("i_a", "i_a")

    def test_named_reference_refuses_no_hint(self, dialect):
        with pytest.raises(ValueError, match="NamedRelationRef"):
            MySQLIndexHintedRelationRef(dialect, Table(dialect, "t"))

    def test_named_reference_refuses_an_empty_list(self, dialect):
        with pytest.raises(ValueError, match="at least one"):
            MySQLIndexHintedRelationRef(
                dialect, Table(dialect, "t"), index_hints=[]
            )

    def test_named_reference_refuses_a_non_list(self, dialect):
        with pytest.raises(TypeError, match="list of MySQLIndexHint"):
            MySQLIndexHintedRelationRef(
                dialect, Table(dialect, "t"), index_hints=self.use_join("i_a")
            )

    def test_named_reference_refuses_a_non_hint_entry(self, dialect):
        with pytest.raises(TypeError, match="MySQLIndexHint"):
            MySQLIndexHintedRelationRef(
                dialect, Table(dialect, "t"), index_hints=["i_a"]
            )

    def test_use_and_force_together_are_refused(self, dialect):
        with pytest.raises(ValueError, match="1221"):
            MySQLIndexHintedRelationRef(
                dialect,
                Table(dialect, "t"),
                index_hints=[
                    self.use_join("i_a"),
                    MySQLIndexHint("FORCE", "JOIN", ("i_b",)),
                ],
            )

    def test_use_and_ignore_together_are_accepted(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            index_hints=[
                self.use_join("i_a"),
                MySQLIndexHint("IGNORE", "JOIN", ("i_b",)),
            ],
        )
        assert ref.to_sql() == (
            "`t` USE INDEX FOR JOIN (`i_a`) IGNORE INDEX FOR JOIN (`i_b`)",
            (),
        )

    def test_force_and_ignore_together_are_accepted(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "t"),
            index_hints=[
                MySQLIndexHint("FORCE", "JOIN", ("i_a",)),
                MySQLIndexHint("IGNORE", "JOIN", ("i_b",)),
            ],
        )
        assert ref.to_sql() == (
            "`t` FORCE INDEX FOR JOIN (`i_a`) IGNORE INDEX FOR JOIN (`i_b`)",
            (),
        )


class TestIndexHintIdentity(IndexHintCase):
    """The node's kind, its registry entry and its place in a query."""

    def test_kind_keeps_the_mysql_word_whole(self):
        assert (
            MySQLIndexHintedRelationRef.kind()
            == "mysql_index_hinted_relation_ref"
        )

    def test_registry_resolves_the_kind(self):
        resolved = MYSQL_EXPRESSION_REGISTRY.resolve_node(
            "mysql_index_hinted_relation_ref"
        )
        assert resolved is MySQLIndexHintedRelationRef

    def test_renders_as_a_query_source(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect, Table(dialect, "t"), index_hints=[self.use_join("i_a")]
        )
        sql, params = QueryStatement(
            dialect, select=[NumericColumn(dialect, "id")], from_=ref
        ).to_sql()
        assert sql == "SELECT `id` FROM `t` USE INDEX FOR JOIN (`i_a`)"
        assert params == ()

    def test_renders_as_a_join_side(self, dialect):
        ref = MySQLIndexHintedRelationRef(
            dialect,
            Table(dialect, "items"),
            alias="i",
            index_hints=[self.use_join("i_a")],
        )
        join = JoinClause(
            dialect,
            left_table=NamedRelationRef(
                dialect, Table(dialect, "orders"), alias="o"
            ),
            right_table=ref,
            join_type=JoinType.INNER,
            condition=ComparisonPredicate(
                dialect,
                "=",
                NumericColumn(dialect, "order_id", "o"),
                NumericColumn(dialect, "id", "i"),
            ),
        )
        sql, params = join.to_sql()
        assert sql == (
            "`orders` AS `o` INNER JOIN `items` AS `i` "
            "USE INDEX FOR JOIN (`i_a`) ON `o`.`order_id` = `i`.`id`"
        )
        assert params == ()

    def test_a_foreign_dialect_refuses_at_render(self):
        sqlite = SQLiteDialect()
        ref = MySQLIndexHintedRelationRef(
            sqlite, Table(sqlite, "t"), index_hints=[self.use_join("i_a")]
        )
        with pytest.raises(UnsupportedFeatureError, match="format_mysql"):
            ref.to_sql()
