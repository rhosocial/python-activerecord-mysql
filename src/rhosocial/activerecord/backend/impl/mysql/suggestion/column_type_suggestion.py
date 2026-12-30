# src/rhosocial/activerecord/backend/impl/mysql/suggestion/column_type_suggestion.py
"""MySQL's answer to "which column class does this Python type mean here".

This module owns the *operation* half of the column-type protocol; the storage
half is :meth:`MySQLDialect.suggest_data_types`. The answer table itself stays
in :mod:`..mixins.column_type` next to the prose that explains every entry, and
the one version-gated refusal is answered here by reading the current dialect's
JSON-function boundary. Keeping the method here, rather than in the mixins
package, follows the backend's rule that a suggestion is an answer, not an
expression: every suggestion method lives under ``suggestion/``.
"""

from rhosocial.activerecord.backend.suggestion.definitions.column_types import (
    ColumnTypeEntry,
    ColumnTypeRequest,
    ColumnTypeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    TypeFallback,
    type_property_reports,
)

from .specific_column_type_suggestion import MySQLSpecificColumnTypeSuggestionMixin

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_COLUMN_TYPE_REQUEST = ColumnTypeRequest()


class MySQLColumnTypeSuggestionMixin(MySQLSpecificColumnTypeSuggestionMixin):
    """MySQL's full framework-committed column-type table, and its narrowing.

    Composed into :class:`~...dialect.MySQLDialect` **ahead of** core's
    :class:`ColumnTypeMixin`, so its :meth:`suggest_column_types` is the one a
    model layer reaches.

    The table stays on :class:`~...mixins.column_type.MySQLColumnTypeMixin` as a
    class attribute because it does not vary by version; the one
    version-dependent entry (:meth:`suggest_column_types` below) is handled by
    copying the dict rather than mutating the shared one, so a per-version
    answer cannot leak into the next dialect created at another version.
    """

    def suggest_column_types(
        self, request: ColumnTypeRequest = _DEFAULT_COLUMN_TYPE_REQUEST
    ) -> ColumnTypeSuggestion:
        """The table above, with ``dict`` refused below MySQL 5.7.

        The one version-dependent entry, and it is a refusal rather than a
        different class.

        **Below 5.7** MySQL 5.6.51 has neither the ``JSON`` column type nor any
        JSON function: the measured failures are ``1064`` for the DDL and
        ``1305 FUNCTION ... JSON_EXTRACT / JSON_VALID / JSON_OBJECT does not
        exist`` for the operations. What a value would bind as is plain text
        that reads back as a ``str``, while every operation a
        :class:`~...column_types.JSONColumn` offers -- ``json_path``,
        ``json_value``, key existence, array length, validity -- failed at the
        server. That is precisely the silent degradation the protocol forbids:
        a default that formats SQL the server rejects, with the error pointing
        at the column rather than at the annotation that asked for it. The
        honest answer is a refusal with typed alternatives, which fails at
        model definition time and points the author at ``UseColumnType``.

        The gate is read from :meth:`MySQLJSONFunctionMixin.supports_json_path`
        (5.7.0, where ``JSON_EXTRACT`` appeared) rather than written here as a
        number, so the column-level answer and the expression-level one cannot
        disagree. It is deliberately the **functions**' boundary and not the
        native type's (5.7.8): between the two the server reads a JSON path
        perfectly well without a JSON column type, and refusing there would
        refuse queries it answers.

        **5.7 and above** :class:`~...column_types.JSONColumn`, measured
        working end to end on 5.7.44 and 8.0.46.

        The containers (``list`` / ``tuple`` / ``set`` / ``frozenset``) keep
        their :class:`~...column_types.JSONColumn` answer below 5.7 as well.
        The same argument as on MariaDB applies, and slightly more strongly
        here: a Python sequence still has length and containment to carry, and
        MySQL 5.6 will store and return the text faithfully (it does not
        normalise it, so whole-column text equality is even *correct* there).
        Refusing five entries to protect one would be a wider refusal than the
        measurement supports -- the measurement refuses the JSON *function*
        family, which is what ``dict`` is made of and what a bare sequence is
        not obliged to use.
        """
        from ..mixins.column_type import MYSQL_COLUMN_TYPES

        entries = {
            python_type: ColumnTypeEntry.valued(column_class)
            for python_type, column_class in MYSQL_COLUMN_TYPES.items()
        }
        if not self.supports_json_path():
            entries[dict] = ColumnTypeEntry.refused(
                (TypeFallback.TEXT_CARRIER, TypeFallback.SUPPLY_DECLARATION),
                "MySQL below 5.7 has no JSON function: a document binds as "
                "text and reads back as str; supply a column with UseColumnType",
            )
        reports = type_property_reports(request.requested, request.requested)
        return ColumnTypeSuggestion.from_table(entries, request, reports)


__all__ = ["MySQLColumnTypeSuggestionMixin"]
