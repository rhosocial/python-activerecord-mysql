# src/rhosocial/activerecord/backend/impl/mysql/mixins/index_hint.py
"""Formatting MySQL's old-style index hints on a table reference."""

from typing import TYPE_CHECKING, List, Tuple

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.impl.mysql.expression.sources import (
        MySQLIndexHintedRelationRef,
    )


class MySQLIndexHintMixin:
    """MySQL's old-style ``USE|FORCE|IGNORE INDEX`` hint list.

    There is no ``supports_index_hint()`` switch, and that is a decision rather
    than an omission. A switch exists to answer "does this server have the
    feature", and no MySQL or MariaDB version answers that with anything but
    yes: both document the same grammar, and neither has a version boundary
    this form arrived at. What decides whether the hints can be formatted here
    is whether this formatter is present, which the dispatch already answers
    with ``UnsupportedFeatureError`` on a dialect that has no
    ``format_mysql_index_hinted_relation``. A switch would be a second answer
    to a question with only one.
    """

    #: No version or configuration decides whether old-style index hints
    #: exist; the presence of the formatter is the capability.
    __capability_gate__ = False

    def format_mysql_index_hinted_relation(
        self, expr: "MySQLIndexHintedRelationRef"
    ) -> Tuple[str, tuple]:
        """Format a relation reference followed by its hint list.

        The name, the ``PARTITION`` clause and the alias are the core
        formatter's: MySQL's grammar puts the hint list after all three, so
        they are formatted first and the hints are appended to that fragment
        rather than rebuilding any of it here.

        Each hint is ``ACTION INDEX FOR <scope> (<index_list>)``. ``INDEX``
        rather than ``KEY``: the two are synonyms in MySQL's grammar, and one
        of them has to be written. ``PRIMARY`` is a reserved word rather than
        an identifier, so it is written bare; every other name is an
        identifier and the dialect's quoting applies to it.

        Args:
            expr: The reference, carrying a non-empty ``index_hints`` tuple.

        Returns:
            A ``(sql, params)`` tuple. A hint is identifiers and keywords, so
            it binds nothing; the parameters are whatever the core formatter
            returned for the name, the partition selection and the alias.

        Raises:
            TypeError: The reference's relation is not a relation; the core
                formatter decides that, before any hint is formatted.
        """
        sql, params = super().format_named_relation(expr)
        hints: List[str] = []
        for hint in expr.index_hints:
            names: List[str] = []
            if hint.primary_key:
                names.append("PRIMARY")
            names.extend(self.format_identifier(name) for name in hint.indexes)
            hints.append(
                f"{hint.action.value} INDEX FOR {hint.scope.value} "
                f"({', '.join(names)})"
            )
        return f"{sql} {' '.join(hints)}", params
