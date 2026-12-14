# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_explain_and_index_suggestions.py
"""MySQL's EXPLAIN-format and index-type suggestions.

The EXPLAIN recommendation is JSON, and the version gate lives on the
capability switch rather than in the suggestion: a server below 5.6.5 cannot
parse ``FORMAT=JSON``, so ``ExplainOptions.resolve`` ignores the recommendation
and keeps the bare statement. The index catalogue lists the ``USING`` types
MySQL's grammar accepts; FULLTEXT and SPATIAL are index kinds, not values of
that clause.
"""

import pytest
from rhosocial.activerecord.backend.expression import (
    Column,
    CreateIndexStatement,
    QueryStatement,
)
from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.expression.statements import (
    ExplainFormat,
    ExplainOptions,
    ExplainStatement,
)
from rhosocial.activerecord.backend.suggestion import (
    IndexTypeRequest,
    IndexTypeSuggestion,
    IndexTypeVerdict,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    ExplainFormatSuggestionSupport,
    IndexTypeSuggestionSupport,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

_VERSIONS = (
    (5, 6, 4),
    (5, 6, 5),
    (5, 7, 0),
    (8, 0, 0),
    (8, 4, 0),
    (9, 7, 0),
)


@pytest.fixture(params=_VERSIONS, ids=lambda version: ".".join(map(str, version)))
def dialect(request):
    return MySQLDialect(request.param)


class TestExplainFormatSuggestion:
    def test_the_dialect_satisfies_the_protocol(self, dialect):
        assert isinstance(dialect, ExplainFormatSuggestionSupport)

    def test_the_recommendation_is_json_once_the_server_parses_it(self, dialect):
        suggestion = dialect.suggest_explain_format()
        if dialect.supports_explain_format_json():
            assert suggestion.format is ExplainFormat.JSON
        else:
            assert suggestion.format is ExplainFormat.TEXT
        assert suggestion.reason

    def test_json_is_only_resolved_once_the_server_parses_it(self, dialect):
        options = ExplainOptions.resolve(dialect)
        if dialect.supports_explain_format_json():
            assert options.format is ExplainFormat.JSON
        else:
            assert options.format is ExplainFormat.TEXT

    def test_an_explicit_format_still_wins(self, dialect):
        options = ExplainOptions.resolve(dialect, format=ExplainFormat.TEXT)
        assert options.format is ExplainFormat.TEXT

    def test_an_explicit_format_name_is_not_overridden(self, dialect):
        options = ExplainOptions.resolve(dialect, format_name="TEXT")
        assert options.format is None
        assert options.format_name == "TEXT"

    def test_the_default_renders_format_json(self, dialect):
        query = QueryStatement(
            dialect,
            select=[Column(dialect, "id")],
            from_=NamedRelationRef(dialect, Table(dialect, "users")),
        )
        options = ExplainOptions.resolve(dialect)
        sql, params = ExplainStatement(dialect, query, options).to_sql()

        expected = "EXPLAIN FORMAT=JSON SELECT `id` FROM `users`"
        if not dialect.supports_explain_format_json():
            expected = "EXPLAIN SELECT `id` FROM `users`"
        assert sql == expected
        assert params == ()

    def test_analyze_keeps_its_own_plan_format(self):
        """ANALYZE cannot combine with JSON; its TREE plan wins the default."""
        dialect = MySQLDialect((8, 0, 18))
        query = QueryStatement(
            dialect,
            select=[Column(dialect, "id")],
            from_=NamedRelationRef(dialect, Table(dialect, "users")),
        )
        options = ExplainOptions.resolve(dialect, analyze=True)
        assert options.format is ExplainFormat.JSON

        sql, params = ExplainStatement(dialect, query, options).to_sql()
        assert sql == "EXPLAIN ANALYZE SELECT `id` FROM `users`"
        assert params == ()


class TestIndexTypeSuggestion:
    def test_the_dialect_satisfies_the_protocol(self, dialect):
        assert isinstance(dialect, IndexTypeSuggestionSupport)

    def test_the_catalogue_lists_btree_and_hash(self, dialect):
        suggestion = dialect.suggest_index_types()

        assert isinstance(suggestion, IndexTypeSuggestion)
        assert suggestion.types == ("BTREE", "HASH")
        assert suggestion.state.value == "absent"

    def test_verdicts_are_case_insensitive(self, dialect):
        suggestion = dialect.suggest_index_types()

        assert suggestion.verdict("btree") is IndexTypeVerdict.LISTED
        assert suggestion.verdict("HASH") is IndexTypeVerdict.LISTED
        # FULLTEXT and SPATIAL are index kinds, not USING types.
        assert suggestion.verdict("FULLTEXT") is IndexTypeVerdict.UNLISTED
        assert suggestion.verdict("SPATIAL") is IndexTypeVerdict.UNLISTED

    def test_a_fulltext_request_has_no_using_catalogue(self, dialect):
        suggestion = dialect.suggest_index_types(IndexTypeRequest(kind="FULLTEXT"))

        assert suggestion.types == ()
        assert suggestion.reason
        assert suggestion.verdict("BTREE") is IndexTypeVerdict.ABSENT

    def test_the_dialect_accepts_the_using_clause(self, dialect):
        assert dialect.supports_index_type() is True

    @pytest.mark.parametrize("index_type", ("BTREE", "HASH"))
    def test_a_suggested_type_renders_the_create_index_clause(self, dialect, index_type):
        suggestion = dialect.suggest_index_types()
        assert suggestion.verdict(index_type) == "listed"

        expr = CreateIndexStatement(
            dialect,
            index=Index(dialect, "idx_probe_index_type"),
            table=Table(dialect, "probe_index_type"),
            columns=["name"],
            index_type=index_type,
        )
        sql, params = expr.to_sql()

        # MySQL reads USING after the key parts, not between table and columns.
        assert sql == (
            "CREATE INDEX `idx_probe_index_type` ON `probe_index_type` "
            f"(`name`) USING {index_type}"
        )
        assert params == ()
