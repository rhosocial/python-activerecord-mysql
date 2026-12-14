# tests/rhosocial/activerecord_mysql_test/feature/basic/ddl/test_data_type_suggestion_third_state.py
"""MySQL's type and adapter suggestions answer with the shared two-state vocabulary.

``published`` and its third verdict (``unpublished``) are gone: a backend with
no decision point is a structural skip in the resolution layer, and a table's
verdict for one key is either ``satisfied/valued`` or ``satisfied/absent``.
"""

from rhosocial.activerecord.backend.suggestion import (
    DataAdapterEntry,
    DataAdapterSuggestion,
    SuggestionAnswerStatus,
    SuggestionValueState,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


def test_mysql_data_type_suggestion_has_two_verdicts():
    suggestion = MySQLDialect((8, 0, 0)).suggest_data_types()

    assert suggestion.verdict(int) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
    )
    assert suggestion.verdict(complex) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
    )
    assert "published" not in {field for field in suggestion.__dataclass_fields__}


def test_data_adapter_suggestion_shares_the_verdict_vocabulary():
    suggestion = DataAdapterSuggestion(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        table={int: DataAdapterEntry.valued(object(), int)},
    )

    assert suggestion.verdict(int) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
    )
    assert suggestion.verdict(complex) == (
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
    )
