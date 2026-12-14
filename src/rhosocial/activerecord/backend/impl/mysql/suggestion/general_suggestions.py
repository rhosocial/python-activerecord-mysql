# src/rhosocial/activerecord/backend/impl/mysql/suggestion/general_suggestions.py
"""MySQL's general suggestion answers (string concatenation, CREATE TABLE layout)."""

from rhosocial.activerecord.backend.suggestion.definitions.create_table_layout import (
    CreateTableLayoutRequest,
    CreateTableLayoutStrategy,
    CreateTableLayoutSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.string_concatenation import (
    StringConcatenationRequest,
    StringConcatenationSuggestion,
    concatenation_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_CREATE_TABLE_LAYOUT_REQUEST = CreateTableLayoutRequest()
#: One immutable default for the concatenation request.
_DEFAULT_STRING_CONCATENATION_REQUEST = StringConcatenationRequest()


class MySQLCreateTableLayoutSuggestionMixin:
    """MySQL inlines both indexes and table comments in ``CREATE TABLE``."""

    def suggest_create_table_layout(
        self, request: CreateTableLayoutRequest = _DEFAULT_CREATE_TABLE_LAYOUT_REQUEST
    ) -> CreateTableLayoutSuggestion:
        """Answer the layout from the capability probes, never from a guess.

        MySQL can inline an index and a table comment when the corresponding
        probe allows it; when both are allowed one statement carries the whole
        table, otherwise the unsupported part becomes its own statement.
        """
        inline_index = self.supports_inline_index()
        inline_comment = self.supports_table_comment()
        strategy = (
            CreateTableLayoutStrategy.SINGLE
            if inline_index and inline_comment
            else CreateTableLayoutStrategy.SPLIT
        )
        honoured = []
        reasons = {}
        for property_ in request.requested:
            if property_.value == "inline_index" and inline_index:
                honoured.append(property_.value)
            elif property_.value == "inline_comment" and inline_comment:
                honoured.append(property_.value)
            elif property_.value == "inline_index":
                reasons[property_.value] = (
                    "this dialect renders indexes as separate statements"
                )
            else:
                reasons[property_.value] = (
                    "this dialect renders table comments as separate statements"
                )
        return CreateTableLayoutSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.VALUED,
            strategy=strategy,
            inline_index=inline_index,
            inline_comment=inline_comment,
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested], honoured, reasons
            ),
        )


class MySQLStringConcatenationSuggestionMixin:
    """MySQL spells string concatenation with the ``CONCAT`` function.

    ``||`` is logical OR in MySQL unless the ``PIPES_AS_CONCAT`` SQL mode is
    set, and the mode is session state the suggestion cannot read, so the
    operator is not offered. A caller who asks for it is refused under
    ``strict`` and downgraded with an ``honoured=False`` report otherwise.
    The declared function name comes from the capability mixin
    (``MySQLFunctionMixin.STRING_CONCATENATION``).
    """

    def suggest_string_concatenation(
        self,
        request: StringConcatenationRequest = _DEFAULT_STRING_CONCATENATION_REQUEST,
    ) -> StringConcatenationSuggestion:
        return concatenation_answer(
            self.STRING_CONCATENATION, request, type(self).__name__
        )


__all__ = [
    "MySQLCreateTableLayoutSuggestionMixin",
    "MySQLStringConcatenationSuggestionMixin",
]
