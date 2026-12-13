# tests/rhosocial/activerecord_mysql_test/feature/basic/ddl/test_data_type_suggestion_third_state.py
"""MySQL's type and adapter suggestions distinguish unpublished from unlisted."""

from dataclasses import replace

from rhosocial.activerecord.backend.suggestion.definitions import DataAdapterSuggestion

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


def test_mysql_data_type_suggestion_has_three_distinct_verdicts():
    suggestion = MySQLDialect((8, 0, 0)).suggest_data_types()

    assert suggestion.verdict(int) == "listed"
    assert suggestion.verdict(complex) == "unlisted"

    unpublished = replace(suggestion, published=False)
    assert unpublished.verdict(int) == "unpublished"


def test_data_adapter_suggestion_shares_the_third_verdict():
    suggestion = DataAdapterSuggestion(table={int: (bool, int)})

    assert suggestion.verdict(int) == "listed"
    assert suggestion.verdict(complex) == "unlisted"

    unpublished = replace(suggestion, published=False)
    assert unpublished.verdict(int) == "unpublished"
