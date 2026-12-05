# src/rhosocial/activerecord/backend/impl/mysql/suggestion/explain_format_suggestion.py
"""MySQL's preferred EXPLAIN format."""

from rhosocial.activerecord.backend.suggestion.definitions import (
    ExplainFormatSuggestion,
)


class MySQLExplainFormatSuggestionMixin:
    """Recommend ``FORMAT=JSON``, which MySQL parses from 5.6.5 onward.

    The version gate is not applied here: ``ExplainOptions.resolve`` asks the
    per-format switch (``supports_explain_format_json``) before using this
    recommendation, so a server below 5.6.5 keeps the historical bare
    ``EXPLAIN`` even though JSON is the modern answer. The recommendation
    itself is therefore stable across versions.
    """

    def suggest_explain_format(self) -> ExplainFormatSuggestion:
        """Return JSON as the format to render when the caller names none."""
        return ExplainFormatSuggestion(
            format="JSON",
            reason=(
                "MySQL supports EXPLAIN FORMAT=JSON from 5.6.5; it carries the "
                "cost estimates and per-table detail the text plan omits"
            ),
        )


__all__ = ["MySQLExplainFormatSuggestionMixin"]
