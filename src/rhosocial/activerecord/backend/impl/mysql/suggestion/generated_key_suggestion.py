# src/rhosocial/activerecord/backend/impl/mysql/suggestion/generated_key_suggestion.py
"""MySQL's generated-key answer.

MySQL's database-generated integer key is the bare ``AUTO_INCREMENT`` column
attribute, formatted by the dialect's own clause. It has no column-level
parameter space, so every option the caller asks for is reported as refused
rather than silently dropped. MySQL has no ``GENERATED ... AS IDENTITY``,
``SERIAL`` or ``SEQUENCE`` column mechanism; a caller asking for one is told so
by name, with ``AUTO_INCREMENT`` as the alternative, never a substitute.

A capability that is false is an answer, not an exception: the suggestion
refuses with alternatives and a reason.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    GeneratedKeyAction,
    GeneratedKeyOrigin,
    GeneratedKeyPreference,
    GeneratedKeyRequest,
    GeneratedKeySuggestion,
    GeneratedMechanism,
    option_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)

from ....expression.statements import AutoIncrementClause

__all__ = ["MySQLGeneratedKeySuggestionMixin"]


class MySQLGeneratedKeySuggestionMixin:
    """MySQL's answer for a requested generated-key declaration."""

    def suggest_generated_key(
        self, request: GeneratedKeyRequest
    ) -> GeneratedKeySuggestion:
        """Answer with ``AUTO_INCREMENT`` or refuse the named preference."""
        preference = request.preference
        if preference in (
            GeneratedKeyPreference.ANY,
            GeneratedKeyPreference.AUTO_INCREMENT,
        ):
            if not self.supports_auto_increment_column():
                return GeneratedKeySuggestion.refused(
                    alternatives=(GeneratedMechanism.AUTO_INCREMENT,),
                    reason=(
                        "this server has withdrawn the AUTO_INCREMENT marker; "
                        "declare the key by hand or supply it from the client"
                    ),
                    options=option_reports(
                        request.options, {}, "AUTO_INCREMENT"
                    ),
                    property_reports=self._generated_key_reports(
                        request, preference_honoured=False
                    ),
                )
            return GeneratedKeySuggestion.valued(
                GeneratedMechanism.AUTO_INCREMENT,
                GeneratedKeyOrigin.NATIVE,
                GeneratedKeyAction.GENERATE,
                storage_type=request.default_type,
                clause=AutoIncrementClause(self),
                options=option_reports(request.options, {}, "AUTO_INCREMENT"),
                property_reports=self._generated_key_reports(
                    request, preference_honoured=True
                ),
            )
        return GeneratedKeySuggestion.refused(
            alternatives=(GeneratedMechanism.AUTO_INCREMENT,),
            reason=(
                f"MySQL has no {preference.value} mechanism for a column; "
                "declare AUTO_INCREMENT or cancel the generated marker."
            ),
            options=option_reports(request.options, {}, preference.value),
            property_reports=self._generated_key_reports(
                request, preference_honoured=False
            ),
        )

    @staticmethod
    def _generated_key_reports(request: GeneratedKeyRequest, preference_honoured: bool):
        """One report per requested property; unhonoured ones explain why."""
        honoured = ["options"]
        reasons = {
            "sequence": "MySQL has no sequence-backed column mechanism",
            "storage_type": "AUTO_INCREMENT keeps the column's declared type",
        }
        if preference_honoured:
            honoured.append("preference")
        else:
            reasons["preference"] = "MySQL can only generate keys with AUTO_INCREMENT"
        return suggestion_property_reports(
            [property_.value for property_ in request.requested],
            honoured,
            reasons,
        )
