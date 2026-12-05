# src/rhosocial/activerecord/backend/impl/mysql/suggestion/index_suggestion.py
"""MySQL's index type catalogue."""

from rhosocial.activerecord.backend.suggestion.definitions import (
    IndexTypeSuggestion,
)


class MySQLIndexTypeSuggestionMixin:
    """The ``USING`` index types MySQL's grammar accepts.

    ``BTREE`` and ``HASH`` are the only members: FULLTEXT and SPATIAL are index
    *kinds* (``CREATE FULLTEXT INDEX`` / ``CREATE SPATIAL INDEX``), not values
    of the ``USING`` clause, so they do not belong in this catalogue.

    ``HASH`` is engine-dependent rather than universal. MEMORY and NDB store
    hash indexes; InnoDB accepts the clause but silently builds a BTREE instead
    of a hash index. The type stays listed because the server parses the
    clause on every engine; a caller that needs an actual hash index must
    choose an engine that provides one.
    """

    def suggest_index_types(self) -> IndexTypeSuggestion:
        """Return the index types a ``CREATE INDEX ... USING`` clause may name."""
        return IndexTypeSuggestion(types=("BTREE", "HASH"))


__all__ = ["MySQLIndexTypeSuggestionMixin"]
