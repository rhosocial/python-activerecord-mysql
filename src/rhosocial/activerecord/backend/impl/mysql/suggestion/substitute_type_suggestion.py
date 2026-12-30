# src/rhosocial/activerecord/backend/impl/mysql/suggestion/substitute_type_suggestion.py
"""MySQL's substitute answers for core concepts it cannot format.

``real``, ``uuid``, ``binary`` / ``varbinary``, ``xml``, ``array`` and
``interval`` each name a class this server does store. The keys stay disjoint
from the formatted concepts because a type that is formatted needs no substitute;
the reasoning for every entry is carried on :meth:`suggest_substitute_types`.
"""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    SubstituteTypeEntry,
    SubstituteTypeRequest,
    SubstituteTypeSuggestion,
    substitute_type_answer,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)
from rhosocial.activerecord.backend.expression.types import (
    DoubleType,
    IntegerType,
    JsonType,
    TextType,
)

from ..expression.types.types import (
    MySQLBinaryType,
    MySQLUUIDType,
    MySQLVarBinaryType,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SUBSTITUTE_TYPE_REQUEST = SubstituteTypeRequest()


class MySQLSubstituteTypeSuggestionMixin:
    """Cross-backend type-consistency suggestions for MySQL."""

    def suggest_substitute_types(
        self, request: SubstituteTypeRequest = _DEFAULT_SUBSTITUTE_TYPE_REQUEST
    ) -> SubstituteTypeSuggestion:
        """Cross-backend type-consistency suggestions for MySQL.

        Every core concept this dialect cannot spell is named here rather than
        left in silence: the caller who asks for one is told what MySQL stores
        instead, which is a usable answer, and the keys stay disjoint from
        ``supports_data_types()`` because a type that is formatted needs no
        substitute.

        ``real``
            MySQL documents ``REAL`` as a synonym of ``DOUBLE`` — and, "if the
            ``REAL_AS_FLOAT`` SQL mode is enabled, ``REAL`` is a synonym for
            ``FLOAT`` rather than ``DOUBLE``". Every wired server reports a
            ``REAL`` column as ``double`` (``float`` under that mode) and never
            writes the word ``real`` back, so the concept cannot round-trip
            through the introspection ``MySQLTypeParser``: the class is the single-precision
            concept on paper, while the column the server creates is the 8-byte
            double (or 4-byte float under the mode). The substitute is
            ``DoubleType`` — what the column actually is in the default mode —
            and :meth:`suggest_substitute_types` carries the same fact into the error
            a caller sees.

        ``uuid``
            MySQL has no UUID type — its data-types chapter is a closed list of
            categories ("numeric types, date and time types, string (character
            and byte) types, spatial types, and the JSON data type", manual
            §13) and ``UUID`` is in none of them. What MySQL *does* document is
            the binary UUID as 16 bytes: ``UUID_TO_BIN()`` "return[s] [the]
            binary UUID [as] a ``VARBINARY(16)`` value" (§14.23). The substitute
            is therefore the 16 raw bytes as a fixed-length column —
            :class:`~...expression.types.types.MySQLUUIDType`, which formats
            ``BINARY(16)``.

            The width is baked into that class rather than left to the caller,
            and it has to be: the mapping names a *class*, and the generic
            ``UUIDType`` carries no length to hand over. Naming the general
            byte-string class instead — as this used to — yields a substitute
            that formats ``BINARY``, and the manual defines that as
            ``BINARY(1)``: "An optional length *M* represents the column length
            in bytes. **If omitted, *M* defaults to 1.**" (§13.3.1). Every
            scenario server agrees: ``CREATE TABLE t (c BINARY)`` reports
            ``binary(1)``, and a 16-byte UUID then fails with error 1406 or is
            truncated to its first byte. A one-byte column silently handed to
            someone who asked for a UUID is the defect this fixes.

            ``BINARY(16)`` rather than ``VARBINARY(16)``: a UUID is *always* 16
            bytes, so the width is a length and not a ceiling, and the padding
            concern that usually argues for ``VARBINARY`` cannot arise. See
            :class:`~...expression.types.types.MySQLUUIDType` for the full
            argument, the storage figures and the manual sections.

        ``binary`` / ``varbinary``
            MySQL *does* have ``BINARY(n)`` and ``VARBINARY(n)``, but the
            framework reaches them through the ``mysql_``-namespaced types,
            which carry the length MySQL requires and get their own dispatch
            keys. Those are therefore the suggested classes for the core
            concepts — a mapping that says "the byte string you want is this
            backend's own type", not a claim that MySQL lacks byte strings.

            The difference from ``uuid`` above is where the length comes from.
            These two core concepts carry a ``length`` field for the caller to
            fill in, so the substitute is a class that *takes* the width; the
            UUID concept carries none, so the substitute is a class that *is*
            the width. That is the whole rule: a substitute must be able to say
            the size on its own when the concept fixes it.

            One asymmetry is MySQL's own grammar, not a choice made here.
            ``BINARY[(M)]`` lets *M* be omitted and defines the omission as
            ``BINARY(1)``, so ``MySQLBinaryType()`` formats ``BINARY`` and is
            genuinely a one-byte column — a legal column, and a legal answer
            for a caller who asked for a one-byte byte string. ``VARBINARY(M)``
            has no optional form: ``CREATE TABLE t (c VARBINARY)`` is a syntax
            error (1064, on every server checked), so ``MySQLVarBinaryType``
            requires its length rather than formatting SQL the server refuses.

        ``xml``
            MySQL has no XML type and no XML validation: an XML document is
            stored as a character string, so ``TextType`` is what this backend
            actually holds. This is not a compromise.

        ``array``
            MySQL has no array type. A list of values is stored as a JSON
            document, so ``JsonType`` is the substitute.

        ``interval``
            MySQL's ``INTERVAL`` is not a column type at all — it is a
            date-arithmetic *keyword*, and ``CREATE TABLE t (c INTERVAL)`` is a
            syntax error. The value it takes is a plain integer count of a unit
            (``DATE_ADD(d, INTERVAL 30 DAY)``), so the number is what a column
            holding a duration stores and ``IntegerType`` is the honest
            substitute; the unit travels with the expression, not with the type.
            ``INT`` has no width that MySQL would fill in differently — its *M*
            is a *display width*, not a storage size — so this one has no
            hidden default to get wrong.
        """
        return substitute_type_answer(
            {
                concept: SubstituteTypeEntry.for_concept(concept, substitution)
                for concept, substitution in {
                    "uuid": MySQLUUIDType,
                    "binary": MySQLBinaryType,
                    "varbinary": MySQLVarBinaryType,
                    "real": DoubleType,
                    "xml": TextType,
                    "array": JsonType,
                    "interval": IntegerType,
                }.items()
            },
            request,
            type_property_reports(request.requested, request.requested),
        )


__all__ = ["MySQLSubstituteTypeSuggestionMixin"]
