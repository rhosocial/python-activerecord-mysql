# src/rhosocial/activerecord/backend/impl/mysql/expression/column_types/column.py
"""MySQL-specific column definition expressions.

MySQL extends the standard column definition with per-column attributes that
have no generic equivalent:

* ``CHARACTER SET <name>`` — column character set.
* ``COLLATE <name>`` — column collation (formatted via the collate clause).
* ``COLUMN_FORMAT {FIXED|DYNAMIC|DEFAULT}`` — NDB column format.
* ``STORAGE {DISK|MEMORY|DEFAULT}`` — NDB storage type.
* ``INVISIBLE`` — column hidden from ``SELECT *``.

These live on ``MySQLColumnDefinition`` (deriving the generic
``ColumnDefinition``) and are formatted by the MySQL
``format_column_definition`` override. They are declared through
``MySQLColumnOptions`` (deriving the generic ``ColumnOptions``).
"""

from enum import Enum
from typing import Optional, TYPE_CHECKING

from rhosocial.activerecord.backend.expression.statements import ColumnDefinition
from rhosocial.activerecord.backend.declaration import ColumnOptions

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.dialect import SQLDialectBase


__all__ = [
    "MySQLColumnFormat",
    "MySQLColumnStorage",
    "MySQLColumnDefinition",
    "MySQLColumnOptions",
]


class MySQLColumnFormat(str, Enum):
    """MySQL NDB ``COLUMN_FORMAT`` values."""
    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__


    FIXED = "FIXED"
    DYNAMIC = "DYNAMIC"
    DEFAULT = "DEFAULT"


class MySQLColumnStorage(str, Enum):
    """MySQL NDB ``STORAGE`` values."""
    #: A member *is* the word it carries; see `SortDirection.__str__`.
    __str__ = str.__str__


    DISK = "DISK"
    MEMORY = "MEMORY"
    DEFAULT = "DEFAULT"


class MySQLColumnDefinition(ColumnDefinition):
    """A MySQL column definition extending the generic one.

    Adds MySQL-only typed attributes: ``character_set``, ``column_format``,
    ``storage`` and ``invisible``. The MySQL ``format_column_definition``
    formats these alongside the generic parts.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        name: str,
        data_type,
        constraints=None,
        comment: Optional[str] = None,
        generated_expression=None,
        attributes=None,
        *,
        character_set: Optional[str] = None,
        column_format: Optional[MySQLColumnFormat] = None,
        storage: Optional[MySQLColumnStorage] = None,
        invisible: Optional[bool] = None,
    ):
        super().__init__(
            dialect,
            name,
            data_type,
            constraints=constraints,
            comment=comment,
            generated_expression=generated_expression,
            attributes=attributes,
        )
        if column_format is not None and not isinstance(column_format, MySQLColumnFormat):
            raise TypeError(
                "column_format must be a MySQLColumnFormat value, "
                f"got {type(column_format).__name__}"
            )
        if storage is not None and not isinstance(storage, MySQLColumnStorage):
            raise TypeError(
                "storage must be a MySQLColumnStorage value, "
                f"got {type(storage).__name__}"
            )
        self.character_set = character_set
        self.column_format = column_format
        self.storage = storage
        self.invisible = invisible


class MySQLColumnOptions(ColumnOptions):
    """MySQL per-column options declaration.

    Carries MySQL-only typed attributes; callers apply them to a
    ``MySQLColumnDefinition`` via :meth:`apply_to`.
    """

    def __init__(
        self,
        *,
        character_set: Optional[str] = None,
        column_format: Optional[MySQLColumnFormat] = None,
        storage: Optional[MySQLColumnStorage] = None,
        invisible: Optional[bool] = None,
    ):
        super().__init__()
        if column_format is not None and not isinstance(column_format, MySQLColumnFormat):
            raise TypeError(
                "column_format must be a MySQLColumnFormat value, "
                f"got {type(column_format).__name__}"
            )
        if storage is not None and not isinstance(storage, MySQLColumnStorage):
            raise TypeError(
                "storage must be a MySQLColumnStorage value, "
                f"got {type(storage).__name__}"
            )
        self.character_set = character_set
        self.column_format = column_format
        self.storage = storage
        self.invisible = invisible

    def column_definition_class(self):
        """Create a ``MySQLColumnDefinition`` for these options."""
        return MySQLColumnDefinition

    def apply_to(self, column) -> None:
        """Transfer the MySQL-only fields onto the column definition."""
        if not isinstance(column, MySQLColumnDefinition):
            raise TypeError(
                "MySQLColumnOptions.apply_to requires a MySQLColumnDefinition, "
                f"got {type(column).__name__}"
            )
        column.character_set = self.character_set
        column.column_format = self.column_format
        column.storage = self.storage
        column.invisible = self.invisible
