# src/rhosocial/activerecord/backend/impl/mysql/suggestion/function_suggestion.py
"""MySQL's SQL-function catalogue answer.

The catalogue is a value, not an expression: ``suggest_functions`` reports
which core and MySQL-only functions this dialect can render, and the dispatch
that renders them stays in the mixins. The version windows it reads remain in
:mod:`..mixins.function`, imported inside the check so this module never closes
a cycle through the mixin package at import time.
"""

from typing import Any, Dict, Optional

from rhosocial.activerecord.backend.suggestion.definitions import FunctionSuggestion


class MySQLFunctionSuggestionMixin:
    """The function catalogue and the per-function version gate behind it."""

    #: Version windows, overridable by the composed dialect mixin; filled
    #: from the mixin package on first use so this module closes no cycle.
    _MYSQL_FUNCTION_VERSIONS: Optional[Dict[str, Any]] = None

    def suggest_functions(self) -> "FunctionSuggestion":
        """Return the SQL function catalogue this dialect renders."""
        from rhosocial.activerecord.backend.expression.functions import __all__ as core_functions

        from rhosocial.activerecord.backend.impl.mysql import functions as mysql_functions

        expression_constructors = {
            "xmlagg",
            "xmlattributes",
            "xmlcomment",
            "xmlconcat",
            "xmlelement",
            "xmlexists",
            "xmlforest",
            "xmlparse",
            "xmlpi",
            "xmlquery",
            "xmlroot",
            "xmlserialize",
            "xmltable",
        }
        supported = set()
        for func_name in core_functions:
            if func_name in expression_constructors:
                continue
            if self._is_mysql_function_supported(func_name):
                supported.add(func_name)

        mysql_funcs = mysql_functions.__all__
        for func_name in mysql_funcs:
            if func_name not in supported and self._is_mysql_function_supported(func_name):
                supported.add(func_name)

        return FunctionSuggestion(frozenset(supported))

    def _is_mysql_function_supported(self, func_name: str) -> bool:
        """Check if a MySQL-specific function is supported based on version.

        This is a capability check, so it answers before adaptation rather
        than raising: a name with no version bound is available on every
        server, and a version-bounded one is not claimed until a version is
        known. ``suggest_functions()`` reports the result as-is.
        """
        table = self._MYSQL_FUNCTION_VERSIONS
        if table is None:
            from ..mixins.function import MYSQL_FUNCTION_VERSIONS as table

        version_range = table.get(func_name)
        if version_range is None:
            return True

        version = self.version_or_none
        if version is None:
            return False

        min_version, max_version = version_range

        if min_version is not None and version < min_version:
            return False

        if max_version is not None and version > max_version:
            return False

        return True


__all__ = ["MySQLFunctionSuggestionMixin"]
