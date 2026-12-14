# src/rhosocial/activerecord/backend/impl/mysql/suggestion/table_options_suggestion.py
"""MySQL's CREATE TABLE option answers: the text encoding and engine it recommends."""

from rhosocial.activerecord.backend.suggestion.definitions.property import (
    suggestion_property_reports,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.definitions.table_options import (
    StorageEngineProfile,
    StorageEngineRequest,
    StorageEngineSuggestion,
    TextEncodingProfile,
    TextEncodingRequest,
    TextEncodingSuggestion,
)

#: One immutable default per request: frozen defaults are safe to share.
_DEFAULT_STORAGE_ENGINE_REQUEST = StorageEngineRequest()
_DEFAULT_TEXT_ENCODING_REQUEST = TextEncodingRequest()

#: The engine MySQL recommends for an ordinary table.
MYSQL_RECOMMENDED_ENGINE = StorageEngineProfile(
    engine="InnoDB",
    transactional=True,
    foreign_keys=True,
    row_locks=True,
    crash_safe=True,
)


class MySQLTextEncodingSuggestionMixin:
    """``utf8mb4``, spelled with the collation this server version defaults to.

    ``utf8mb4`` is available on every version this backend supports (5.5.3 is
    the floor and the backend's floor is 5.6), so no fallback charset is
    needed. The collation is version-specific rather than fixed: 8.0 shipped
    the ``0900`` series and made ``utf8mb4_0900_ai_ci`` the server's default,
    while an earlier server's default for that charset is
    ``utf8mb4_general_ci``. Recommending the server's own default keeps the
    suggestion honest on both sides of that boundary.
    """

    #: MySQL 8.0+'s default collation for utf8mb4.
    _UTF8MB4_DEFAULT_COLLATION_0900 = "utf8mb4_0900_ai_ci"
    #: MySQL 5.6/5.7's default collation for utf8mb4.
    _UTF8MB4_DEFAULT_COLLATION_LEGACY = "utf8mb4_general_ci"

    def suggest_text_encoding(
        self, request: TextEncodingRequest = _DEFAULT_TEXT_ENCODING_REQUEST
    ) -> TextEncodingSuggestion:
        """Return ``utf8mb4`` and the version's own default collation.

        A request that requires supplementary planes is satisfied: ``utf8mb4``
        is the only MySQL charset that stores all four bytes (``utf8mb3``
        cannot). There is no alternative to name here -- every MySQL version
        this backend supports has ``utf8mb4``.
        """
        if self.version_at_least((8, 0, 0)):
            collation = self._UTF8MB4_DEFAULT_COLLATION_0900
            reason = "MySQL 8.0+ defaults utf8mb4 to this collation"
        else:
            collation = self._UTF8MB4_DEFAULT_COLLATION_LEGACY
            reason = "MySQL 5.6/5.7 defaults utf8mb4 to this collation"
        profile = TextEncodingProfile(
            charset="utf8mb4",
            collation=collation,
            supplementary_planes=True,
        )
        return TextEncodingSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.VALUED,
            selected=profile,
            reason=f"{reason}; utf8mb4 stores the full BMP and emoji",
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [
                    property_.value
                    for property_ in request.requested
                    if property_.value
                    in {"charset", "collation", "supplementary_planes"}
                ],
            ),
        )


class MySQLStorageEngineSuggestionMixin:
    """``InnoDB``, the engine that carries transactions and foreign keys."""

    def suggest_storage_engine(
        self, request: StorageEngineRequest = _DEFAULT_STORAGE_ENGINE_REQUEST
    ) -> StorageEngineSuggestion:
        """Select InnoDB, which satisfies every need the request can state."""
        profile = MYSQL_RECOMMENDED_ENGINE
        return StorageEngineSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.VALUED,
            selected=profile,
            reason=(
                "InnoDB is MySQL's default engine and the built-in one that "
                "provides transactions, row-level locking and foreign keys"
            ),
            property_reports=suggestion_property_reports(
                [property_.value for property_ in request.requested],
                [property_.value for property_ in request.requested],
            ),
        )


__all__ = [
    "MYSQL_RECOMMENDED_ENGINE",
    "MySQLTextEncodingSuggestionMixin",
    "MySQLStorageEngineSuggestionMixin",
]
