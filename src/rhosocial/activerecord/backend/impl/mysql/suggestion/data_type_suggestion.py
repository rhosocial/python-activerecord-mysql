# src/rhosocial/activerecord/backend/impl/mysql/suggestion/data_type_suggestion.py
"""MySQL's **suggested data types**: what a bare field is declared as here.

The DDL half of the type answer; :mod:`.column_type_suggestion` is the
operation half.

Shapes this server forces:

* **a document's natural home is ``JSON``**, and the four sequence entries
  share it: MySQL has no array type, and its ``JSON`` column already holds an
  array, so ``list``/``tuple``/``set``/``frozenset`` all spend the same word.
* **a UUID is 16 raw bytes.** MySQL has no ``UUID`` type, so ``BINARY(16)``
  is the storage the backend's own adapter writes; a text form would waste
  four times the width and lose the fixed-length guarantee.
* **a bit string is text here.** The adapter writes the value as its digits
  (or bytes), so ``TEXT`` is the carrier a bare ``BitString`` round-trips
  through; ``BIT(n)`` would need a width the annotation does not carry.
* **a vector is text here.** MySQL 9's ``VECTOR`` needs a dimension, and the
  adapter's text form (``[1.0,2.0]``) round-trips through a text column.

The three parameter-carrying families (``Vector``, ``Range``, ``Multirange``)
therefore name text carriers, and a field that wants the server's native type
declares it with ``UseSqlType``. No key answers ``None``: a suggestion is what
a bare field gets, and taking the table away from the caller is not an answer.

The answer table itself stays in :mod:`.data_type_suggestions` next to the
comments that justify every entry; each call returns a fresh dict whose values
are that module's read-only templates, so the derivation binds a dialect on a
copy of the single entry it uses.
"""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    DataTypeEntry,
    DataTypeRequest,
    DataTypeSuggestion,
    data_type_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_TYPE_REQUEST = DataTypeRequest()


class MySQLDataTypeSuggestionMixin:
    """MySQL's answer to "what declaration does a bare field get here"."""

    def suggest_data_types(
        self, request: DataTypeRequest = _DEFAULT_DATA_TYPE_REQUEST
    ) -> DataTypeSuggestion:
        """Answer every framework-modelled key with a renderable declaration."""
        from .data_type_suggestions import MYSQL_DATA_TYPE_SUGGESTIONS

        entries = {
            python_type: DataTypeEntry.valued(data_type)
            for python_type, data_type in MYSQL_DATA_TYPE_SUGGESTIONS.items()
            if data_type is not None
        }
        reports = type_property_reports(request.requested, request.requested)
        return data_type_answer(entries, request, DataTypeSuggestion, reports)


__all__ = ["MySQLDataTypeSuggestionMixin"]
