# src/rhosocial/activerecord/backend/impl/mysql/mixins/load_xml.py
from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table

from .object_kind import require_kind

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLLoadXMLStatement,
    )


class MySQLLoadXMLLMixin:
    """MySQL LOAD XML statement support."""

    #: One capability question, one switch: ``supports_load_xml``.
    __capability_gate__ = True

    def supports_load_xml(self) -> bool:
        return True

    def validate_load_xml_gate(self, expr: "MySQLLoadXMLStatement") -> bool:
        """One check: LOAD XML is supported. Returns True or raises."""
        if not self.supports_load_xml():
            raise UnsupportedFeatureError(self.name, "LOAD XML")
        return True

    def _escape_file_path_atom(self, file_path: str) -> str:
        """Escape a declared file-path atom; MySQL treats backslash as escape."""
        return file_path.replace("\\", "\\\\").replace("'", "\\'")

    def format_mysql_load_xml_statement(self, expr: "MySQLLoadXMLStatement") -> Tuple[str, tuple]:
        """Format ``LOAD XML ... INFILE ... INTO TABLE ...``.

        Raises:
            TypeError: ``expr.table`` is not a Table. LOAD XML writes rows, so a
                wrong kind there would be formatted as a statement loading into whatever
                object's name was supplied.
        """
        require_kind(expr.table, Table, "MySQLLoadXMLStatement.table")
        self.validate_load_xml_gate(expr)
        expr.validate(strict=self.strict_validation)

        parts = ["LOAD XML"]

        if expr.priority.value:
            parts.append(expr.priority.value)
        elif expr.local:
            parts.append("LOCAL")

        parts.append("INFILE")
        file_path_escaped = self._escape_file_path_atom(expr.file_path)
        parts.append(f"'{file_path_escaped}'")

        if expr.conflict_mode.value:
            parts.append(expr.conflict_mode.value)

        parts.append("INTO TABLE")
        parts.append(expr.table.to_sql()[0])

        if expr.character_set:
            parts.append(f"CHARACTER SET {expr.character_set}")

        if expr.rows_identified_by:
            parts.append(f"ROWS IDENTIFIED BY '<{expr.rows_identified_by}>'")

        if expr.ignore_count is not None:
            parts.append(f"IGNORE {expr.ignore_count} {expr.ignore_unit}")

        return " ".join(parts), ()