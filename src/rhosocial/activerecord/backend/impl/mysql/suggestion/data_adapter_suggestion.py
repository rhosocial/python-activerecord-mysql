# src/rhosocial/activerecord/backend/impl/mysql/suggestion/data_adapter_suggestion.py
"""MySQL's suggested **value adapters**: how a Python value crosses the wire.

The adapter suggestion is a value answer, not an expression, so it lives
beside the other suggestions rather than in the backend mixin. The registry
itself belongs to the backend instance; this mixin only reads it.

The table is sparse: a key absent from it means the driver binds that value
natively. A key present with no registered adapter is an explicit refusal --
there is a value that needs adapting but no adapter -- and is never folded into
the same absence as native pass-through.
"""

import logging

from rhosocial.activerecord.backend.adapters.portable import PORTABLE_TYPE_MAPPINGS
from rhosocial.activerecord.backend.base.type_adaption import merge_adapter_suggestions
from rhosocial.activerecord.backend.suggestion.definitions.data_adapters import (
    DataAdapterEntry,
    DataAdapterRequest,
    DataAdapterSuggestion,
    data_adapter_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    TypeFallback,
    type_property_reports,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_DATA_ADAPTER_REQUEST = DataAdapterRequest()


class MySQLDataAdapterSuggestionMixin:
    """Provides default type adapter suggestions for MySQL."""

    def suggest_data_adapters(
        self, request: DataAdapterRequest = _DEFAULT_DATA_ADAPTER_REQUEST
    ) -> DataAdapterSuggestion:
        """Provide default type adapter suggestions for MySQL.

        The framework's portable defaults are the base; MySQL merges its own
        pairs on top, including the neutral families it carries as TEXT/BLOB.
        A pair with no registered adapter becomes a refusal entry naming the
        ways out, not a silently missing key.
        """
        from datetime import date, datetime, time
        from decimal import Decimal
        from enum import Enum
        from uuid import UUID

        from rhosocial.activerecord.backend.adapters.bitstring import BitString
        from rhosocial.activerecord.backend.adapters.geometry import Geometry
        from rhosocial.activerecord.backend.adapters.network import IPAddress, MacAddress
        from rhosocial.activerecord.backend.adapters.range import Multirange, Range
        from rhosocial.activerecord.backend.adapters.vector import Vector
        base = merge_adapter_suggestions({}, PORTABLE_TYPE_MAPPINGS, self.adapter_registry)

        type_mappings = [
            (bool, int),
            (datetime, str),
            (date, str),
            (time, str),
            (Decimal, float),
            (UUID, str),
            (dict, str),
            (list, str),
            (Enum, str),
            (set, str),
            (frozenset, str),
            # Neutral families: MySQL carries them as TEXT/BLOB text.
            (Geometry, str),
            (Vector, str),
            (BitString, str),
            (Range, str),
            (Multirange, str),
            (MacAddress, str),
            (IPAddress, str),
        ]

        merged = merge_adapter_suggestions(base, type_mappings, self.adapter_registry)
        entries = {}
        for py_type, pair in merged.items():
            if pair is None or pair[0] is None:
                entries[py_type] = DataAdapterEntry.refused(
                    (TypeFallback.SUPPLY_DECLARATION, TypeFallback.NATIVE_PASSTHROUGH),
                    "no adapter is registered for this type; declare one with "
                    "UseAdapter or let the driver bind it natively",
                )
            else:
                entries[py_type] = DataAdapterEntry.valued(*pair)
        for py_type, db_type in type_mappings:
            if py_type not in merged:
                self.log(
                    logging.DEBUG,
                    f"No adapter found for ({py_type.__name__}, {db_type.__name__}). "
                    "Suggestion will not be provided for this type.",
                )
        reports = type_property_reports(request.requested, request.requested)
        return data_adapter_answer(entries, request, DataAdapterSuggestion, reports)


__all__ = ["MySQLDataAdapterSuggestionMixin"]
