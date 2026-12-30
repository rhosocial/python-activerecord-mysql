# src/rhosocial/activerecord/backend/impl/mysql/expression/query_parts/table_options.py
"""MySQL-specific CREATE TABLE options.

MySQL adds table-level options that have no generic equivalent:

* ``ENGINE=<name>`` — storage engine.
* ``DEFAULT CHARSET=<name>`` — table character set.
* ``COLLATE=<name>`` — table collation.

These live on ``MySQLCreateTableOptions`` (deriving the generic
``CreateTableOptions``) and are formatted by the MySQL
``format_create_table_statement`` override. MySQL does **not** share them with
any other backend.
"""

from typing import TYPE_CHECKING, Any, Optional, cast

from rhosocial.activerecord.backend.expression.statements import CreateTableOptions

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.dialect import SQLDialectBase


__all__ = [
    "MySQLCreateTableOptions",
]


from ..value_types.table_options import MySQLRowFormat


class MySQLCreateTableOptions(CreateTableOptions):
    """A MySQL CREATE TABLE options declaration extending the generic one.

    Adds the MySQL-only ``engine`` / ``charset`` / ``collate`` /
    ``auto_increment`` / ``row_format`` table options.
    """

    def __init__(
        self,
        dialect: "SQLDialectBase",
        *,
        or_replace: bool = False,
        comment: Optional[str] = None,
        engine: Optional[object] = None,
        charset: Optional[object] = None,
        collate: Optional[str] = None,
        auto_increment: Optional[int] = None,
        row_format: Optional[object] = None,
    ):
        super().__init__(dialect, or_replace=or_replace, comment=comment)
        self.engine = (
            dialect.validate_storage_engine_name(engine) if engine is not None else None
        )
        self.charset = (
            dialect.validate_charset_name(charset) if charset is not None else None
        )
        self.collate = (
            dialect.validate_collation_by_name(collate) if collate is not None else None
        )
        if auto_increment is not None and (
            not isinstance(auto_increment, int) or auto_increment <= 0
        ):
            raise ValueError(
                f"auto_increment must be a positive int, got {auto_increment!r}"
            )
        self.auto_increment = auto_increment
        self.row_format = self._normalize_row_format(row_format)

    @classmethod
    def recommended(cls, dialect: "SQLDialectBase") -> "MySQLCreateTableOptions":
        """Options carrying what *dialect* recommends for an ordinary table.

        ``engine`` / ``charset`` / ``collate`` are read from the dialect's own
        storage-engine and text-encoding suggestions (InnoDB, plus ``utf8mb4``
        with the collation the server version defaults to). This is opt-in
        sugar: the default constructor still declares no table options at all,
        so a caller who supplies nothing gets the server's own table defaults.

        The values go through the same validators as explicit arguments, so a
        recommendation the dialect would refuse fails here instead of formatting
        SQL the server rejects. Every MySQL dialect implements the two
        suggestion protocols this reads.
        """
        suggester = cast(Any, dialect)
        engine = suggester.suggest_storage_engine().selected
        encoding = suggester.suggest_text_encoding().selected
        return cls(
            dialect,
            engine=engine.engine if engine is not None else None,
            charset=encoding.charset if encoding is not None else None,
            collate=encoding.collation if encoding is not None else None,
        )

    @staticmethod
    def _normalize_row_format(value: Optional[object]) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, MySQLRowFormat):
            return value.value
        if isinstance(value, str):
            normalized = value.upper()
            if normalized in {member.value for member in MySQLRowFormat}:
                return normalized
            raise ValueError(f"Unsupported MySQL ROW_FORMAT: {value!r}")
        raise TypeError(
            f"row_format must be MySQLRowFormat or str, got {type(value).__name__}"
        )
