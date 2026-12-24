# src/rhosocial/activerecord/backend/impl/mysql/expression/sources/index_hint.py
"""MySQL old-style index hints attached to a table reference.

MySQL's grammar reads (MySQL 8.4 Reference Manual §10.9.4, and MariaDB spells
the same form):

    tbl_name [[AS] alias] [index_hint_list]
    index_hint:
        USE|FORCE|IGNORE {INDEX|KEY}
            [FOR {JOIN|ORDER BY|GROUP BY}] (index_list)

The hint belongs to the *table reference*, not to the statement, so this node
extends :class:`~rhosocial.activerecord.backend.expression.sources.NamedRelationRef`
rather than standing beside it: everything a reference already carries -- the
name, the ``PARTITION`` clause and the alias -- stays the core node's, and the
hint list is appended after it.

Two refusals are deliberate and structural rather than stylistic:

* the ``FOR`` scope has **no** omitted form here. MySQL reads a hint with no
  ``FOR`` as applying to all three scopes; MariaDB reads it as ``FOR JOIN``.
  The two servers disagree about the meaning of the omitted word, so a hint
  written without one would mean different things on each, and the node
  declines to spell it. ``scope`` is therefore a required field and there is
  no ``ALL`` member to stand in for "every scope".
* ``USE INDEX ()`` is not expressible. MySQL's manual documents an empty index
  list (and states that it is the same as writing no hint at all); MariaDB's
  documents nothing of the sort. The list must therefore name at least one
  index, or set ``primary_key=True`` to name ``PRIMARY``.

Phase 2 of the design -- MySQL 8.4's intention that index-level optimizer hints
(``/*+ INDEX(t i) */``) supersede this form -- is not here. This module is the
old-style form only.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple, TYPE_CHECKING

from rhosocial.activerecord.backend.expression.objects.base import SchemaObject
from rhosocial.activerecord.backend.expression.sources.relation import NamedRelationRef

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.dialect.base import SQLDialectBase
    from rhosocial.activerecord.backend.expression.query_parts.partition_selection import (
        PartitionSelection,
    )

__all__ = [
    "MySQLIndexHintAction",
    "MySQLIndexHintScope",
    "MySQLIndexHint",
    "MySQLIndexHintedRelationRef",
]


class MySQLIndexHintAction(str, Enum):
    """Which of the three hint actions a hint carries."""

    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__

    USE = "USE"
    FORCE = "FORCE"
    IGNORE = "IGNORE"


class MySQLIndexHintScope(str, Enum):
    """The ``FOR`` scope a hint applies to.

    A member's value is the two- or three-word spelling MySQL reads after
    ``FOR``: ``JOIN``, ``ORDER BY``, ``GROUP BY``.
    """

    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__

    JOIN = "JOIN"
    ORDER_BY = "ORDER BY"
    GROUP_BY = "GROUP BY"


@dataclass(frozen=True)
class MySQLIndexHint:
    """One ``USE|FORCE|IGNORE INDEX FOR <scope> (<index_list>)`` hint.

    The node is frozen and validates its own shape at construction, because a
    hint is a value object: two hints with the same words are the same hint,
    and a malformed one can never reach a formatter.

    Attributes:
        action: ``USE``, ``FORCE`` or ``IGNORE``. Members and their words are
            both accepted, case-insensitively.
        scope: ``JOIN``, ``ORDER BY`` or ``GROUP BY``. There is deliberately no
            omitted form: MySQL reads an omitted scope as all three scopes and
            MariaDB reads it as ``FOR JOIN``, so the meaning of the omission is
            the one thing the two servers do not agree on.
        indexes: The index names the hint lists. MySQL writes ``PRIMARY``
            unquoted, so it is not a name here -- see ``primary_key``.
        primary_key: Whether ``PRIMARY`` is listed. Kept separate from
            ``indexes`` because ``PRIMARY`` is a reserved word, not an
            identifier, and must never be quoted.

    Raises:
        ValueError: A word is not one of the legal values, an index name is
            empty or whitespace, a name is spelled ``PRIMARY``, or no index is
            named at all.
        TypeError: An index-name container or entry is not the expected type,
            or ``primary_key`` is not a bool.
    """

    action: MySQLIndexHintAction
    scope: MySQLIndexHintScope
    indexes: Tuple[str, ...] = ()
    primary_key: bool = False

    def __post_init__(self) -> None:
        """Coerce the two words to their members and check the rest."""
        object.__setattr__(self, "action", self.action_of(self.action))
        object.__setattr__(self, "scope", self.scope_of(self.scope))
        object.__setattr__(self, "indexes", self.indexes_of(self.indexes))
        if not isinstance(self.primary_key, bool):
            raise TypeError(
                "primary_key must be a bool, got "
                f"{type(self.primary_key).__name__}"
            )
        if not self.indexes and not self.primary_key:
            raise ValueError(
                "a MySQL index hint must name at least one index, or set "
                "primary_key=True; USE INDEX () is deliberately not "
                "expressible here because MySQL documents an empty list and "
                "MariaDB does not"
            )

    # -- coercion -----------------------------------------------------------

    @staticmethod
    def action_of(value: Any) -> MySQLIndexHintAction:
        """The action member *value* names, or a refusal listing the words.

        Args:
            value: A :class:`MySQLIndexHintAction` member, or one of its words
                in any case.

        Returns:
            The member.

        Raises:
            ValueError: *value* is none of the three words.
        """
        if isinstance(value, MySQLIndexHintAction):
            return value
        if isinstance(value, str):
            for member in MySQLIndexHintAction:
                if member.value.casefold() == value.casefold():
                    return member
        raise ValueError(
            "action must be MySQLIndexHintAction or one of the words "
            f"'USE', 'FORCE', 'IGNORE' (case-insensitive), got {value!r}"
        )

    @staticmethod
    def scope_of(value: Any) -> MySQLIndexHintScope:
        """The scope member *value* names, or a refusal listing the words.

        Args:
            value: A :class:`MySQLIndexHintScope` member, or one of its words
                (``JOIN``, ``ORDER BY``, ``GROUP BY``) in any case.

        Returns:
            The member.

        Raises:
            ValueError: *value* is none of the three words.
        """
        if isinstance(value, MySQLIndexHintScope):
            return value
        if isinstance(value, str):
            for member in MySQLIndexHintScope:
                if member.value.casefold() == value.casefold():
                    return member
        raise ValueError(
            "scope must be MySQLIndexHintScope or one of the words "
            f"'JOIN', 'ORDER BY', 'GROUP BY' (case-insensitive), got {value!r}; "
            "there is no omitted-scope form, because MySQL reads it as every "
            "scope and MariaDB reads it as FOR JOIN"
        )

    @classmethod
    def indexes_of(cls, value: Any) -> Tuple[str, ...]:
        """The index names *value* lists, checked and stored as a tuple.

        Args:
            value: A list or tuple of index names.

        Returns:
            The names, in order, as a tuple.

        Raises:
            TypeError: *value* is not a list or tuple, an entry is not a str,
                or *value* is a bare string.
            ValueError: A name is empty or contains whitespace, or a name is
                spelled ``PRIMARY``.
        """
        if isinstance(value, str):
            raise TypeError(
                "indexes must be a list or tuple of index names, not a single "
                "string; a bare string would be read one character at a time"
            )
        if not isinstance(value, (list, tuple)):
            raise TypeError(
                "indexes must be a list or tuple of index names, got "
                f"{type(value).__name__}"
            )
        names: List[str] = []
        for position, name in enumerate(value):
            if not isinstance(name, str):
                raise TypeError(
                    f"indexes[{position}] must be str, got "
                    f"{type(name).__name__}"
                )
            if not name or name != name.strip():
                raise ValueError(
                    f"indexes[{position}] must be a non-empty name with no "
                    f"surrounding whitespace, got {name!r}"
                )
            if name.casefold() == "primary":
                raise ValueError(
                    f"indexes[{position}] is {name!r}, but PRIMARY is not an "
                    "index name here; pass primary_key=True so it is rendered "
                    "as the reserved word rather than a quoted identifier"
                )
            names.append(name)
        return tuple(names)

    # -- construction -------------------------------------------------------

    @staticmethod
    def for_every_scope(
        action: Any,
        indexes: Sequence[str],
        primary_key: bool = False,
    ) -> Tuple["MySQLIndexHint", ...]:
        """One hint per scope, in the order MySQL writes them.

        ``USE INDEX FOR JOIN (i) FOR ORDER BY (i) FOR GROUP BY (i)`` is three
        hints, not one with three scopes: MySQL's grammar repeats the action
        for each scope, so a caller that means "every scope" states three
        hints and this factory saves spelling them out.

        Args:
            action: The action every hint carries.
            indexes: The index names every hint lists.
            primary_key: Whether every hint also lists ``PRIMARY``.

        Returns:
            Exactly three hints -- ``JOIN``, ``ORDER BY``, ``GROUP BY``.
        """
        return tuple(
            MySQLIndexHint(
                action=action,
                scope=scope,
                indexes=indexes,
                primary_key=primary_key,
            )
            for scope in MySQLIndexHintScope
        )


class MySQLIndexHintedRelationRef(NamedRelationRef):
    """A ``FROM`` clause reading a relation, with its index hints attached.

    The node is the core reference plus a non-empty hint list; when there is no
    hint to attach, :class:`~...sources.NamedRelationRef` is the node to use and
    this one refuses to be an elaborate alias for it.
    """

    __slots__ = ("index_hints",)

    @property
    def format_method(self) -> str:
        """The dialect formatting method that renders this reference."""
        return "format_mysql_index_hinted_relation"

    def __init__(
        self,
        dialect: "SQLDialectBase",
        relation: SchemaObject,
        temporal_options: Optional[Dict[str, Any]] = None,
        alias: Optional[str] = None,
        alias_need_quote: bool = True,
        partition: Optional["PartitionSelection"] = None,
        *,
        index_hints: Optional[List[MySQLIndexHint]] = None,
    ) -> None:
        """Point this reference at a relation and list its index hints.

        Args:
            dialect: The dialect that will render this reference.
            relation: The relation being read; the core node's contract,
                including its refusal of an index or a sequence, applies
                unchanged.
            temporal_options: Engine-specific time-travel clauses, or ``None``.
            alias: Name this source is known by inside the query.
            alias_need_quote: Whether the alias is quoted when rendered.
            partition: Explicit partition selection, or ``None``.
            index_hints: The hints to append after the name, the ``PARTITION``
                clause and the alias. Required, and at least one entry.

        Raises:
            ValueError: ``index_hints`` is ``None`` or empty (use
                :class:`~...sources.NamedRelationRef` then), or the list mixes
                ``USE`` with ``FORCE``.
            TypeError: ``index_hints`` is not a list, or an entry is not a
                :class:`MySQLIndexHint`.

        Note:
            ``USE`` together with ``IGNORE``, and ``FORCE`` together with
            ``IGNORE``, are accepted: MySQL allows them. Only ``USE`` and
            ``FORCE`` are mutually exclusive, and the server says so with error
            1221 rather than with a warning.
        """
        super().__init__(
            dialect,
            relation,
            temporal_options=temporal_options,
            alias=alias,
            alias_need_quote=alias_need_quote,
            partition=partition,
        )

        if index_hints is None:
            raise ValueError(
                "index_hints is required; a reference with no hint is a "
                "NamedRelationRef, which already exists"
            )
        if not isinstance(index_hints, (list, tuple)):
            raise TypeError(
                "index_hints must be a list of MySQLIndexHint, got "
                f"{type(index_hints).__name__}"
            )
        if not index_hints:
            raise ValueError(
                "index_hints must hold at least one hint; a reference with no "
                "hint is a NamedRelationRef, which already exists"
            )
        for position, hint in enumerate(index_hints):
            if not isinstance(hint, MySQLIndexHint):
                raise TypeError(
                    f"index_hints[{position}] must be a MySQLIndexHint, got "
                    f"{type(hint).__name__}"
                )
        actions = {hint.action for hint in index_hints}
        if (
            MySQLIndexHintAction.USE in actions
            and MySQLIndexHintAction.FORCE in actions
        ):
            raise ValueError(
                "USE INDEX cannot be combined with FORCE INDEX for one table: "
                "MySQL rejects it with server error 1221 ('Incorrect usage of "
                "USE INDEX and FORCE INDEX'). Keep one of the two, or pair "
                "either with IGNORE INDEX"
            )
        self.index_hints: Tuple[MySQLIndexHint, ...] = tuple(index_hints)
