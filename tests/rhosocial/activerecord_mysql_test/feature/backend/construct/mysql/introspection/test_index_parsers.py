# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/mysql/introspection/test_index_parsers.py
"""Offline parser tests for ``information_schema.STATISTICS`` rows.

No server is needed: ``parse_indexes`` is a pure function over the rows an
:class:`IntrospectorExecutor` would have returned, and every fact pinned here is
one the catalogue reports rather than one this backend derives.

What is pinned is the per-column mapping that lets a consumer reason about an
index instead of guessing:

* ``SUB_PART`` becomes ``prefix_length``, and ``NULL`` means the whole value is
  indexed;
* a functional key part has no ``COLUMN_NAME`` and carries its text in
  ``EXPRESSION``, so its ``name`` is empty and ``expression`` is set;
* ``COLLATION = 'D'`` becomes ``is_descending``;
* ``IS_VISIBLE = 'NO'`` becomes ``is_visible=False``;
* ``is_included`` is never true, because MySQL has no ``INCLUDE`` clause;
* a row from a server whose projection has no such columns defaults to the
  answer that server can actually give (full column, ascending, visible), never
  to a guess about a fact nobody asked for.

The row shape is the one the statement's projection produces -- upper-case
information_schema names, in the order the catalogue reports them.
"""

from types import SimpleNamespace

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.introspection.introspector import (
    MySQLIntrospectorMixin,
)
from rhosocial.activerecord.backend.introspection.types import (
    IndexInfo,
    IndexType,
)


def _mixin() -> MySQLIntrospectorMixin:
    mixin = MySQLIntrospectorMixin()
    mixin._backend = SimpleNamespace(
        dialect=MySQLDialect(version=(8, 4, 0)),
        config=SimpleNamespace(database="app"),
    )
    return mixin


def _row(**overrides):
    """One STATISTICS row as the 8.0.13-and-later projection returns it."""
    row = {
        "INDEX_NAME": "idx_name",
        "NON_UNIQUE": 1,
        "SEQ_IN_INDEX": 1,
        "COLUMN_NAME": "name",
        "INDEX_TYPE": "BTREE",
        "SUB_PART": None,
        "NULLABLE": "YES",
        "COLLATION": "A",
        "IS_VISIBLE": "YES",
        "EXPRESSION": None,
    }
    row.update(overrides)
    return row


def _index(rows, name="idx_name"):
    indexes = _mixin().parse_indexes(rows, "users", "app")
    return next(index for index in indexes if index.name == name)


class TestKeyPartFacts:
    """What one key part stores, per column."""

    def test_a_plain_key_part_is_the_whole_column(self):
        part = _index([_row()]).columns[0]

        assert part.name == "name"
        assert part.ordinal_position == 1
        assert part.prefix_length is None
        assert part.expression is None
        assert part.is_descending is False
        assert part.is_included is False

    def test_a_prefix_key_part_reports_its_sub_part(self):
        """``SUB_PART`` is the length of the fragment the index stores."""
        part = _index([_row(SUB_PART=10)]).columns[0]

        assert part.prefix_length == 10
        assert part.name == "name"

    def test_a_composite_index_can_prefix_only_one_part(self):
        """The prefix is per key part, so the parts must not share one value."""
        index = _index(
            [
                _row(SEQ_IN_INDEX=1, COLUMN_NAME="name", SUB_PART=None),
                _row(SEQ_IN_INDEX=2, COLUMN_NAME="email", SUB_PART=8),
            ]
        )

        assert [part.name for part in index.columns] == ["name", "email"]
        assert [part.prefix_length for part in index.columns] == [None, 8]

    def test_a_functional_key_part_has_no_column_and_carries_its_text(self):
        """``COLUMN_NAME`` is NULL for an expression key; the text is the key."""
        part = _index(
            [_row(COLUMN_NAME=None, EXPRESSION="(`n` * 2)")]  # what 8.0.46 reports
        ).columns[0]

        assert part.name == ""
        assert part.expression == "(`n` * 2)"
        assert part.prefix_length is None

    def test_a_functional_key_part_without_its_text_is_still_an_expression(self):
        """No column name and no text is an expression key whose text was unread.

        The alternative -- reporting a plain column named ``""`` -- would let a
        consumer match a query column the index does not store.
        """
        part = _index([_row(COLUMN_NAME=None, EXPRESSION=None)]).columns[0]

        assert part.name == ""
        assert part.expression == ""

    def test_a_descending_key_part_reads_collation_d(self):
        part = _index([_row(COLLATION="D")]).columns[0]

        assert part.is_descending is True

    def test_an_ascending_key_part_reads_collation_a(self):
        part = _index([_row(COLLATION="A")]).columns[0]

        assert part.is_descending is False

    def test_a_key_part_without_a_collation_is_not_descending(self):
        """A FULLTEXT or spatial key part reports NULL sorting; that is ascending."""
        part = _index([_row(COLLATION=None)]).columns[0]

        assert part.is_descending is False

    def test_a_composite_index_can_order_each_part_differently(self):
        index = _index(
            [
                _row(SEQ_IN_INDEX=1, COLUMN_NAME="name", COLLATION="A"),
                _row(SEQ_IN_INDEX=2, COLUMN_NAME="created_at", COLLATION="D"),
            ]
        )

        assert [part.is_descending for part in index.columns] == [False, True]

    def test_no_key_part_is_ever_included(self):
        """MySQL has no ``INCLUDE``: every stored column is a key column."""
        index = _index(
            [
                _row(SEQ_IN_INDEX=1, COLUMN_NAME="name"),
                _row(SEQ_IN_INDEX=2, COLUMN_NAME="email"),
            ]
        )

        assert all(part.is_included is False for part in index.columns)


class TestIndexVisibility:
    """``IS_VISIBLE`` is an index fact, not a per-part one."""

    def test_an_invisible_index_reports_no(self):
        index = _index([_row(IS_VISIBLE="NO")])

        assert index.is_visible is False

    def test_a_visible_index_reports_yes(self):
        index = _index([_row(IS_VISIBLE="YES")])

        assert index.is_visible is True

    def test_visibility_is_read_from_the_index_s_first_part(self):
        """Every part of one index reports one visibility, so grouping is safe."""
        index = _index(
            [
                _row(SEQ_IN_INDEX=1, COLUMN_NAME="name", IS_VISIBLE="NO"),
                _row(SEQ_IN_INDEX=2, COLUMN_NAME="n", IS_VISIBLE="NO"),
            ]
        )

        assert index.is_visible is False


class TestOlderServerRows:
    """A projection with no new columns must default to what that server can say."""

    def _baseline_row(self, **overrides):
        """A 5.6/5.7 row: no ``COLLATION``, ``IS_VISIBLE`` or ``EXPRESSION`` key."""
        row = {
            "INDEX_NAME": "idx_name",
            "NON_UNIQUE": 1,
            "SEQ_IN_INDEX": 1,
            "COLUMN_NAME": "name",
            "INDEX_TYPE": "BTREE",
            "SUB_PART": None,
            "NULLABLE": "YES",
        }
        row.update(overrides)
        return row

    def test_a_row_without_the_new_columns_defaults_to_full_ascending_visible(self):
        part = _index([self._baseline_row()]).columns[0]
        index = _index([self._baseline_row()])

        assert part.prefix_length is None
        assert part.expression is None
        assert part.is_descending is False
        assert index.is_visible is True

    def test_sub_part_absent_means_the_whole_value_is_indexed(self):
        part = _index([self._baseline_row(SUB_PART=None)]).columns[0]

        assert part.prefix_length is None

    def test_an_invisible_index_cannot_exist_on_a_server_that_does_not_report_it(self):
        """``True`` here is the engine's default answer, not a guess.

        A release whose projection has no ``IS_VISIBLE`` is a release that cannot
        hide an index, so no index on it is hidden.
        """
        index = _index([self._baseline_row(NON_UNIQUE=0)])

        assert index.is_visible is True
        assert index.is_unique is True


class TestIndexIdentity:
    """The fields that were already read keep their meaning."""

    def test_the_primary_key_is_unique_and_primary(self):
        index = _index(
            [_row(INDEX_NAME="PRIMARY", NON_UNIQUE=0, COLUMN_NAME="id")], name="PRIMARY"
        )

        assert index.is_primary is True
        assert index.is_unique is True
        assert index.index_type is IndexType.BTREE

    def test_a_unique_index_is_unique_but_not_primary(self):
        index = _index(
            [_row(INDEX_NAME="uq_email", NON_UNIQUE=0, COLUMN_NAME="email")],
            name="uq_email",
        )

        assert index.is_unique is True
        assert index.is_primary is False

    def test_a_regular_index_is_neither(self):
        index = _index([_row()])

        assert index.is_unique is False
        assert index.is_primary is False

    def test_a_fulltext_index_keeps_its_type(self):
        index = _index([_row(INDEX_TYPE="FULLTEXT", COLUMN_NAME="content")])

        assert index.index_type is IndexType.FULLTEXT

    def test_no_index_has_a_partial_predicate(self):
        """MySQL has no partial index, so ``filter_condition`` has nothing to be."""
        index = _index([_row()])

        assert index.filter_condition is None

    def test_the_records_carry_the_table_and_schema_they_were_read_for(self):
        indexes = _mixin().parse_indexes([_row()], "users", "app")

        assert indexes[0].table_name == "users"
        assert indexes[0].schema == "app"


class TestPartOrdering:
    """Key order is ``SEQ_IN_INDEX``, and grouping follows the index name."""

    def test_parts_are_ordered_by_their_sequence(self):
        index = _index(
            [
                _row(SEQ_IN_INDEX=1, COLUMN_NAME="name"),
                _row(SEQ_IN_INDEX=2, COLUMN_NAME="email"),
                _row(SEQ_IN_INDEX=3, COLUMN_NAME="created_at"),
            ]
        )

        assert [part.name for part in index.columns] == ["name", "email", "created_at"]
        assert [part.ordinal_position for part in index.columns] == [1, 2, 3]

    def test_two_indexes_are_grouped_by_name_even_if_rows_interleave(self):
        index = _mixin().parse_indexes(
            [
                _row(SEQ_IN_INDEX=1, COLUMN_NAME="name"),
                _row(INDEX_NAME="idx_other", SEQ_IN_INDEX=1, COLUMN_NAME="email"),
                _row(SEQ_IN_INDEX=2, COLUMN_NAME="n"),
            ],
            "users",
            "app",
        )
        parts = {index.name: [part.name for part in index.columns] for index in index}

        assert parts == {"idx_name": ["name", "n"], "idx_other": ["email"]}

    def test_a_row_stream_with_no_rows_answers_no_indexes(self):
        assert _mixin().parse_indexes([], "users", "app") == []

    def test_every_record_is_an_index_info(self):
        indexes = _mixin().parse_indexes([_row(), _row(INDEX_NAME="idx_other")], "users", "app")

        assert all(isinstance(index, IndexInfo) for index in indexes)
