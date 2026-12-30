# src/rhosocial/activerecord/backend/impl/mysql/suggestion/_change_refusal.py
"""Create an explained change-point answer.

The four migration decision points keep their own judgement and operation
chains. These helpers only attach the shared answer vocabulary: ``status`` /
``state`` for the verdict, ``reason`` for prose, ``alternatives`` for mechanisms
that can still do the job, and one ``SuggestionPropertyReport`` per requested
property. A refusal is always ``refused`` + ``absent`` + non-empty alternatives
+ a reason -- never a bare ``None``.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Optional, Sequence

from ....suggestion.definitions.change_plan import (
    ChangePointAnswerBase,
    ChangePointProperty,
    change_point_reports,
)
from ....suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)

__all__ = ["absent", "refuse", "valued"]


def _name(item) -> str:
    """The vocabulary name of a property or a plain string."""
    return item.value if isinstance(item, ChangePointProperty) else str(item)


def _reports(
    request,
    honoured: Iterable[str] = (),
    reasons: Optional[Mapping[str, str]] = None,
):
    honoured_names = {_name(item) for item in honoured}
    reason_map = {_name(key): text for key, text in (reasons or {}).items()}
    # Every unhonoured property explains itself, even when a caller forgot to
    # name it: a report with an empty reason would be a dead end.
    for item in request.requested:
        name = _name(item)
        if name not in honoured_names and name not in reason_map:
            reason_map[name] = "not used by this decision"
    return change_point_reports(request.requested, honoured_names, reason_map)


def valued(
    answer_cls: type,
    request,
    operations: Sequence[object],
    *,
    honoured: Iterable[str] = (),
    reasons: Optional[Mapping[str, str]] = None,
) -> ChangePointAnswerBase:
    """An answer carrying an ordered, executable operation chain."""
    return answer_cls(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.VALUED,
        tuple(operations),
        property_reports=_reports(request, honoured, reasons),
    )


def absent(
    answer_cls: type,
    request,
    *,
    honoured: Iterable[str] = (),
    reasons: Optional[Mapping[str, str]] = None,
    reason: str = "",
) -> ChangePointAnswerBase:
    """A satisfied answer with nothing to do (no change, or no action needed)."""
    return answer_cls(
        SuggestionAnswerStatus.SATISFIED,
        SuggestionValueState.ABSENT,
        reason=reason,
        property_reports=_reports(request, honoured, reasons),
    )


def refuse(
    answer_cls: type,
    request,
    *,
    honoured: Iterable[str] = (),
    reasons: Optional[Mapping[str, str]] = None,
    reason: str,
    alternatives: Sequence[object],
) -> ChangePointAnswerBase:
    """An explicit refusal naming the mechanisms that can still do the job."""
    return answer_cls(
        SuggestionAnswerStatus.REFUSED,
        SuggestionValueState.ABSENT,
        alternatives=tuple(alternatives),
        reason=reason,
        property_reports=_reports(request, honoured, reasons),
    )
