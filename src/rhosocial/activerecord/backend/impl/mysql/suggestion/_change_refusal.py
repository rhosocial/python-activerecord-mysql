# src/rhosocial/activerecord/backend/impl/mysql/suggestion/_change_refusal.py
"""Build an explained ``operations=False`` answer for a change point.

The four migration decision points keep their own judgement and operation
chains. This helper only attaches the explanation a refusal now carries:
``reason`` for the refusal itself, ``alternatives`` for a mechanism that can
still do the job, and one ``SuggestionPropertyReport`` per requested property.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Iterable, Mapping, Optional, Sequence, TypeVar

from ....suggestion.definitions import suggestion_property_reports

PointT = TypeVar("PointT")

__all__ = ["refuse"]


def refuse(
    point: PointT,
    *,
    requested: Sequence[str],
    honoured: Iterable[str] = (),
    reasons: Optional[Mapping[str, str]] = None,
    reason: str,
    alternatives: Sequence[str] = (),
) -> PointT:
    """Return ``point`` with ``operations=False`` and its explanation filled.

    ``honoured`` lists the requested properties the decision could use; every
    other requested property is reported as not honoured with its entry from
    ``reasons``. The judgement itself is already decided by the caller.

    ``alternatives`` names a mechanism that can still do the job. Every caller
    passes the members of the vocabulary its value object types the field as
    (``ChangePointFallback``, or ``PartitionFallback`` for the partition scheme
    change); the members are ``str``-Enums, so the shared entry accepts them
    without knowing which point called.
    """
    return replace(
        point,
        operations=False,
        alternatives=tuple(alternatives),
        reason=reason,
        property_reports=suggestion_property_reports(requested, honoured, reasons),
    )
