# src/rhosocial/activerecord/backend/impl/mysql/suggestion/generated_key_suggestion.py
"""MySQL's generated-key answer.

MySQL's database-generated integer key is the bare ``AUTO_INCREMENT`` column
attribute, rendered by the dialect's own clause. It has no column-level
parameter space, so every option the caller asks for is reported as refused
rather than silently dropped. MySQL has no ``GENERATED ... AS IDENTITY``,
``SERIAL`` or ``SEQUENCE`` column mechanism; a caller asking for one is told so
by name, with ``AUTO_INCREMENT`` as the alternative, never a substitute.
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
                from ....dialect.exceptions import UnsupportedFeatureError

                raise UnsupportedFeatureError(
                    self.name,
                    "AUTO_INCREMENT column",
                    "This dialect has withdrawn support for the AUTO_INCREMENT marker.",
                )
            return GeneratedKeySuggestion(
                mechanism=GeneratedMechanism.AUTO_INCREMENT,
                origin=GeneratedKeyOrigin.NATIVE,
                action=GeneratedKeyAction.GENERATE,
                storage_type=request.default_type,
                clause=AutoIncrementClause(self),
                options=option_reports(request.options, {}, "AUTO_INCREMENT"),
            )
        return GeneratedKeySuggestion(
            mechanism=GeneratedMechanism.NONE,
            origin=GeneratedKeyOrigin.ABSENT,
            action=GeneratedKeyAction.UNSUPPORTED,
            options=option_reports(request.options, {}, preference.value),
            alternatives=(GeneratedMechanism.AUTO_INCREMENT,),
            reason=(
                f"MySQL has no {preference.value} mechanism for a column; "
                "declare AUTO_INCREMENT or cancel the generated marker."
            ),
        )
