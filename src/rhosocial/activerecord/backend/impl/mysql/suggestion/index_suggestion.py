# src/rhosocial/activerecord/backend/impl/mysql/suggestion/index_suggestion.py
"""MySQL's index type catalogue."""

from rhosocial.activerecord.backend.suggestion.definitions.index_type import (
    IndexTypeRequest,
    IndexTypeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)

#: MySQL's ``USING`` access methods.
MYSQL_INDEX_TYPES = ("BTREE", "HASH")

#: Index kinds whose grammar takes no ``USING`` clause.
MYSQL_NO_USING_KINDS = frozenset({"FULLTEXT", "SPATIAL"})

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_INDEX_TYPE_REQUEST = IndexTypeRequest()


class MySQLIndexTypeSuggestionMixin:
    """The ``USING`` index types MySQL's grammar accepts.

    ``BTREE`` and ``HASH`` are the only members: FULLTEXT and SPATIAL are index
    *kinds* (``CREATE FULLTEXT INDEX`` / ``CREATE SPATIAL INDEX``), not values
    of the ``USING`` clause, so they do not belong in this catalogue. A request
    that names one of those kinds is answered with an empty catalogue and a
    reason, because its grammar takes no ``USING`` clause at all.

    ``HASH`` is engine-dependent rather than universal. MEMORY and NDB store
    hash indexes; InnoDB accepts the clause but silently builds a BTREE instead
    of a hash index. The type stays listed because the server parses the
    clause on every engine; a caller that needs an actual hash index must
    choose an engine that provides one.
    """

    def suggest_index_types(
        self, request: IndexTypeRequest = _DEFAULT_INDEX_TYPE_REQUEST
    ) -> IndexTypeSuggestion:
        """Answer the access-method catalogue for one request."""
        if request.kind is not None and request.kind.upper() in MYSQL_NO_USING_KINDS:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.ABSENT,
                types=(),
                reason=(
                    f"{request.kind.upper()} indexes take no USING clause; "
                    "BTREE/HASH apply to ordinary indexes only"
                ),
                property_reports=suggestion_property_reports(
                    [property_.value for property_ in request.requested],
                    [],
                    {
                        "types": "this index kind has no USING access methods",
                        "using_clause": "this index kind has no USING clause",
                    },
                ),
            )

        types = MYSQL_INDEX_TYPES
        honoured = ["types", "using_clause"]
        reports = suggestion_property_reports(
            [property_.value for property_ in request.requested], honoured
        )
        if request.preferred is None:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.ABSENT,
                types,
                property_reports=reports,
            )
        preferred = request.preferred.upper()
        if preferred in types:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.SATISFIED,
                SuggestionValueState.VALUED,
                types,
                type=preferred,
                property_reports=reports,
            )
        if request.strict:
            return IndexTypeSuggestion(
                SuggestionAnswerStatus.REFUSED,
                SuggestionValueState.ABSENT,
                types,
                alternatives=types,
                reason=f"MySQL has no {preferred} index type for the USING clause",
                property_reports=suggestion_property_reports(
                    [property_.value for property_ in request.requested],
                    [],
                    {
                        "types": f"MySQL has no {preferred} index type",
                        "using_clause": "no USING clause is rendered without a type",
                    },
                ),
            )
        return IndexTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            types,
            reason=f"{preferred} is unavailable; the dialect keeps its default",
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [],
                {
                    "types": f"MySQL has no {preferred} index type",
                    "using_clause": "no USING clause is rendered for the default",
                },
            ),
        )


__all__ = [
    "MYSQL_INDEX_TYPES",
    "MYSQL_NO_USING_KINDS",
    "MySQLIndexTypeSuggestionMixin",
]
