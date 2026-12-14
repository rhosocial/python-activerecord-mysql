# src/rhosocial/activerecord/backend/impl/mysql/suggestion/explain_format_suggestion.py
"""MySQL's preferred EXPLAIN format."""

from rhosocial.activerecord.backend.expression.statements import ExplainFormat
from rhosocial.activerecord.backend.suggestion import (
    ExplainFormatRequest,
    ExplainFormatSuggestion,
    ExplainProperty,
    SuggestionAnswerStatus,
    SuggestionValueState,
    suggestion_property_reports,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_REQUEST = ExplainFormatRequest()


class MySQLExplainFormatSuggestionMixin:
    """Recommend ``FORMAT=JSON``, which MySQL parses from 5.6.5 onward.

    The version gate is applied here through the per-format switches: a server
    below 5.6.5 keeps the bare ``EXPLAIN`` (TEXT) even though JSON is the modern
    answer, and TREE/TRADITIONAL only join the catalogue from 8.0.16. A
    preference the server cannot parse is refused when ``strict`` and reported
    as not honoured when it silently falls back to the default.
    """

    def _available_explain_formats(self):
        """The format words this server parses, in increasing specificity."""
        formats = [ExplainFormat.TEXT]
        if self.supports_explain_format_json():
            formats.append(ExplainFormat.JSON)
        if self.supports_explain_format_tree():
            formats.append(ExplainFormat.TREE)
        if self.supports_explain_format_traditional():
            formats.append(ExplainFormat.TRADITIONAL)
        return tuple(formats)

    def _recommended_explain_format(self):
        """JSON once the server parses it; TEXT is the only older spelling."""
        if self.supports_explain_format_json():
            return ExplainFormat.JSON
        return ExplainFormat.TEXT

    def _explain_property_reports(
        self, request: ExplainFormatRequest, format_honoured: bool, format_reason: str = ""
    ):
        """One report per requested property, with an honest reason when not honoured."""
        honoured = []
        reasons = {}
        if format_honoured:
            honoured.append(ExplainProperty.FORMAT.value)
        elif format_reason:
            reasons[ExplainProperty.FORMAT.value] = format_reason
        if request.analyze:
            if self.supports_explain_analyze():
                honoured.append(ExplainProperty.ANALYZE.value)
                honoured.append(ExplainProperty.ACTUAL_PLAN.value)
            else:
                reason = "EXPLAIN ANALYZE requires MySQL 8.0.18"
                reasons[ExplainProperty.ANALYZE.value] = reason
                reasons[ExplainProperty.ACTUAL_PLAN.value] = reason
        else:
            reason = "the request asks for an estimated plan"
            reasons[ExplainProperty.ANALYZE.value] = reason
            reasons[ExplainProperty.ACTUAL_PLAN.value] = reason
        if any(table.partitioned for table in request.tables):
            honoured.append(ExplainProperty.PARTITION_PRUNING.value)
        else:
            reasons[ExplainProperty.PARTITION_PRUNING.value] = "no partitioned table was supplied"
        return suggestion_property_reports(
            [property_.value for property_ in request.requested], honoured, reasons
        )

    def suggest_explain_format(
        self, request: ExplainFormatRequest = _DEFAULT_REQUEST
    ) -> ExplainFormatSuggestion:
        """Answer the shared EXPLAIN-format question for this server."""
        available = self._available_explain_formats()
        preferred = request.preferred
        if preferred is not None and preferred in available:
            return ExplainFormatSuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                format=preferred,
                reason=f"MySQL parses FORMAT={preferred.value} on this server",
                property_reports=self._explain_property_reports(request, True),
            )
        if preferred is not None:
            unavailable = f"MySQL does not parse FORMAT={preferred.value} on this server"
            if request.strict:
                return ExplainFormatSuggestion(
                    status=SuggestionAnswerStatus.REFUSED,
                    state=SuggestionValueState.ABSENT,
                    alternatives=available,
                    reason=(
                        f"{unavailable}; available formats are "
                        f"{', '.join(fmt.value for fmt in available)}"
                    ),
                    property_reports=self._explain_property_reports(request, False, unavailable),
                )
            chosen = self._recommended_explain_format()
            return ExplainFormatSuggestion(
                status=SuggestionAnswerStatus.SATISFIED,
                state=SuggestionValueState.VALUED,
                format=chosen,
                reason=f"{unavailable}; the dialect keeps its {chosen.value} default",
                property_reports=self._explain_property_reports(request, False, unavailable),
            )
        chosen = self._recommended_explain_format()
        reason = (
            "MySQL supports EXPLAIN FORMAT=JSON from 5.6.5; it carries the cost "
            "estimates and per-table detail the text plan omits"
            if chosen is ExplainFormat.JSON
            else "MySQL below 5.6.5 only parses the classic text plan"
        )
        return ExplainFormatSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.VALUED,
            format=chosen,
            reason=reason,
            property_reports=self._explain_property_reports(request, True),
        )


__all__ = ["MySQLExplainFormatSuggestionMixin"]
