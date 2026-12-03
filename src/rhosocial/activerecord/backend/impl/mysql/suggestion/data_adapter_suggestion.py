# src/rhosocial/activerecord/backend/impl/mysql/suggestion/data_adapter_suggestion.py
"""MySQL's suggested **value adapters**: how a Python value crosses the wire.

The adapter suggestion is a value answer, not an expression, so it lives
beside the other suggestions rather than in the backend mixin. The registry
itself belongs to the backend instance; this mixin only reads it.
"""

import logging

from rhosocial.activerecord.backend.adapters.portable import PORTABLE_TYPE_MAPPINGS
from rhosocial.activerecord.backend.base.type_adaption import merge_adapter_suggestions
from rhosocial.activerecord.backend.suggestion.definitions import (
    DataAdapterSuggestion,
)


class MySQLDataAdapterSuggestionMixin:
    """Provides default type adapter suggestions for MySQL."""

    def suggest_data_adapters(self) -> DataAdapterSuggestion:
        """Provides default type adapter suggestions for MySQL.

        The framework's portable defaults are the base; MySQL merges its own
        pairs on top, including the neutral families it carries as TEXT/BLOB.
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

        suggestions = merge_adapter_suggestions(base, type_mappings, self.adapter_registry)
        for py_type, db_type in type_mappings:
            if py_type not in suggestions:
                self.log(
                    logging.DEBUG,
                    f"No adapter found for ({py_type.__name__}, {db_type.__name__}). "
                    "Suggestion will not be provided for this type.",
                )
        return DataAdapterSuggestion(table=suggestions)


__all__ = ["MySQLDataAdapterSuggestionMixin"]
