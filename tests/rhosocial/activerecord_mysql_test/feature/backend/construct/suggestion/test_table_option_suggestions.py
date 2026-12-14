# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_table_option_suggestions.py
"""The engine and text-encoding suggestions feed real MySQL table options.

The model derivation does not auto-consume these two suggestions, but that does
not make them unusable: ``ENGINE=`` / ``DEFAULT CHARSET=`` / ``COLLATE=`` are
DDL a caller can declare. These tests take the recommendations exactly as a
user would, pass them into ``MySQLCreateTableOptions`` (directly and through a
declared model), and assert the rendered SQL carries them.

The recommendations are also checked against the dialect's own validators: a
suggestion the dialect would refuse would be worse than no suggestion at all.
"""

import pytest
from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnPrimaryKeyConstraint,
    CreateTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.types import IntegerType

from rhosocial.activerecord.base.derivation import _TableDeriver
from rhosocial.activerecord.model import ActiveRecord

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression import MySQLCreateTableOptions

_VERSIONS = (
    (5, 6, 0),
    (5, 7, 0),
    (8, 0, 0),
    (8, 4, 0),
    (9, 7, 0),
)


@pytest.fixture(params=_VERSIONS, ids=lambda version: ".".join(map(str, version)))
def dialect(request):
    return MySQLDialect(request.param)


def _create_table(dialect, table_name, options):
    columns = [
        ColumnDefinition(
            dialect,
            "id",
            IntegerType(dialect),
            constraints=[ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))],
        )
    ]
    return CreateTableStatement(
        dialect,
        Table(dialect, table_name),
        columns,
        table_options=options,
    )


def _declared_model(dialect, table_name):
    """A real model whose declaration hands the recommendations to the DDL layer."""

    class DeclaredRecommendedOptions:
        record_id: int

        @classmethod
        def table_name(cls):
            return table_name

        @classmethod
        def table_options(cls):
            return MySQLCreateTableOptions.recommended(dialect)

    class Model(DeclaredRecommendedOptions, ActiveRecord):
        pass

    return Model


def _suggestions(dialect):
    return (
        dialect.suggest_storage_engine().selected,
        dialect.suggest_text_encoding().selected,
    )


class TestSuggestionsAreValidNames:
    def test_suggested_values_pass_the_dialects_own_validators(self, dialect):
        engine, encoding = _suggestions(dialect)

        assert dialect.validate_storage_engine_name(engine.engine) == engine.engine
        assert dialect.validate_charset_name(encoding.charset) == encoding.charset
        assert dialect.validate_collation_by_name(encoding.collation) == encoding.collation

        assert engine.engine in dialect.supported_storage_engines()
        assert encoding.charset in dialect.supported_charsets()
        assert encoding.collation in dialect.supported_collations(encoding.charset)
        assert engine.transactional is True

    def test_recommended_collation_tracks_the_server_default(self, dialect):
        _, encoding = _suggestions(dialect)
        expected = (
            "utf8mb4_0900_ai_ci" if dialect.version_at_least((8, 0, 0)) else "utf8mb4_general_ci"
        )
        assert encoding.charset == "utf8mb4"
        assert encoding.collation == expected


class TestSuggestionsFeedTheOptions:
    def test_explicit_construction_renders_the_suggested_values(self, dialect):
        engine, encoding = _suggestions(dialect)
        options = MySQLCreateTableOptions(
            dialect,
            engine=engine.engine,
            charset=encoding.charset,
            collate=encoding.collation,
        )
        sql, params = _create_table(dialect, "suggested_options", options).to_sql()

        assert f"ENGINE='{engine.engine}'" in sql
        assert f"DEFAULT CHARSET='{encoding.charset}'" in sql
        assert f"COLLATE='{encoding.collation}'" in sql
        assert params == ()

    def test_recommended_matches_the_two_suggestions(self, dialect):
        engine, encoding = _suggestions(dialect)
        options = MySQLCreateTableOptions.recommended(dialect)

        assert options.engine == engine.engine
        assert options.charset == encoding.charset
        assert options.collate == encoding.collation

    def test_a_declared_model_renders_the_recommended_values(self, dialect):
        model = _declared_model(dialect, "suggested_options_model")
        engine, encoding = _suggestions(dialect)
        sql, params = _TableDeriver(model, dialect).create_statement().to_sql()

        assert f"ENGINE='{engine.engine}'" in sql
        assert f"DEFAULT CHARSET='{encoding.charset}'" in sql
        assert f"COLLATE='{encoding.collation}'" in sql
        assert params == ()

    def test_default_construction_still_declares_no_options(self, dialect):
        """The recommendation is opt-in; bare construction is unchanged."""
        options = MySQLCreateTableOptions(dialect)

        assert (options.engine, options.charset, options.collate) == (None, None, None)
