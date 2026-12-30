# src/rhosocial/activerecord/backend/impl/mysql/mixins/routine.py
from typing import TYPE_CHECKING, Protocol, Tuple, runtime_checkable

from rhosocial.activerecord.backend.expression.objects import RoutineObject

from .object_kind import require_kind


@runtime_checkable
class _SQLRenderable(Protocol):
    """A value that formats itself to SQL."""

    def to_sql(self) -> Tuple[str, tuple]: ...

if TYPE_CHECKING:  # pragma: no cover
    from rhosocial.activerecord.backend.impl.mysql.expression.statements import (
        MySQLCallStatement,
        MySQLCreateProcedureStatement,
        MySQLDropProcedureStatement,
        MySQLCreateFunctionStatement,
        MySQLDropFunctionStatement,
    )


class MySQLRoutineMixin:
    """MySQL stored routine (procedure / function / CALL) support."""

    #: CREATE/DROP PROCEDURE, CREATE/DROP FUNCTION and CALL are separate
    #: statements, each with its own probe.
    __capability_kind__ = "container"

    def _format_param(self, param) -> str:
        """Format a stored-routine parameter definition.

        A param may be a plain string (``IN name TYPE``), a tuple
        ``(mode, name, type)``, or ``(name, type)``.
        """
        if isinstance(param, tuple):
            if len(param) == 3:
                mode, name, type_sql = param
                return f"{mode} {self.format_identifier(name)} {type_sql}"
            if len(param) == 2:
                name, type_sql = param
                return f"{self.format_identifier(name)} {type_sql}"
            raise ValueError(f"Invalid parameter definition: {param!r}")
        return str(param)

    def supports_procedure(self) -> bool:
        return True

    def supports_stored_function(self) -> bool:
        return True

    def supports_call(self) -> bool:
        return True

    def format_mysql_create_procedure_statement(
        self,
        expr: "MySQLCreateProcedureStatement",
    ) -> Tuple[str, tuple]:
        """Format ``CREATE PROCEDURE name(params) body``.

        Raises:
            TypeError: ``expr.name`` is not a routine object. The check is here
                rather than only in ``expr.validate`` because that runs under
                ``strict_validation`` and can be switched off; a name of the
                wrong kind must not depend on a formatting strictness flag.
        """
        require_kind(expr.name, RoutineObject, "MySQLCreateProcedureStatement.name")
        expr.validate(strict=self.strict_validation)
        parts = ["CREATE PROCEDURE", expr.name.to_sql()[0]]
        params = ", ".join(self._format_param(p) for p in expr.params)
        parts.append(f"({params})")
        if expr.body:
            parts.append(expr.body)
        return " ".join(parts), ()

    def format_mysql_drop_procedure_statement(
        self,
        expr: "MySQLDropProcedureStatement",
    ) -> Tuple[str, tuple]:
        """Format ``DROP PROCEDURE [IF EXISTS] name``.

        Raises:
            TypeError: ``expr.name`` is not a routine object.
        """
        require_kind(expr.name, RoutineObject, "MySQLDropProcedureStatement.name")
        expr.validate(strict=self.strict_validation)
        parts = ["DROP PROCEDURE"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.name.to_sql()[0])
        return " ".join(parts), ()

    def format_mysql_create_function_statement(
        self,
        expr: "MySQLCreateFunctionStatement",
    ) -> Tuple[str, tuple]:
        """Format ``CREATE FUNCTION name(params) RETURNS type body``.

        This is the entry :class:`MySQLCreateFunctionStatement` names. It is
        deliberately not an override of core's
        ``format_create_function_statement``: that node carries
        ``function``/``parameters``/``language`` where this one carries
        ``name``/``params``/``returns``, so one entry could read only one of
        the two shapes and raised ``AttributeError`` on the other. Core's
        entry formats core's node again.

        Raises:
            TypeError: ``expr.name`` is not a routine object.
        """
        require_kind(expr.name, RoutineObject, "MySQLCreateFunctionStatement.name")
        expr.validate(strict=self.strict_validation)
        parts = ["CREATE FUNCTION", expr.name.to_sql()[0]]
        params = ", ".join(self._format_param(p) for p in expr.params)
        parts.append(f"({params})")
        parts.append(f"RETURNS {expr.returns}")
        if expr.deterministic:
            parts.append("DETERMINISTIC")
        if expr.body:
            parts.append(expr.body)
        return " ".join(parts), ()

    def format_mysql_drop_function_statement(
        self,
        expr: "MySQLDropFunctionStatement",
    ) -> Tuple[str, tuple]:
        """Format ``DROP FUNCTION [IF EXISTS] name`` (stored function).

        The entry :class:`MySQLDropFunctionStatement` names, for the reason
        given on :meth:`format_mysql_create_function_statement`.

        Raises:
            TypeError: ``expr.name`` is not a routine object.
        """
        require_kind(expr.name, RoutineObject, "MySQLDropFunctionStatement.name")
        expr.validate(strict=self.strict_validation)
        parts = ["DROP FUNCTION"]
        if expr.if_exists:
            parts.append("IF EXISTS")
        parts.append(expr.name.to_sql()[0])
        return " ".join(parts), ()

    def format_mysql_call_statement(self, expr: "MySQLCallStatement") -> Tuple[str, tuple]:
        """Format ``CALL name([args])``.

        Raises:
            TypeError: ``expr.name`` is not a routine object.
        """
        require_kind(expr.name, RoutineObject, "MySQLCallStatement.name")
        expr.validate(strict=self.strict_validation)
        params = []
        arg_parts = []
        for arg in expr.args:
            if isinstance(arg, _SQLRenderable):
                sql, p = arg.to_sql()
                arg_parts.append(sql)
                params.extend(p)
            elif arg is None:
                arg_parts.append("NULL")
            else:
                arg_parts.append(self.get_parameter_placeholder())
                params.append(arg)
        call_name = expr.name.to_sql()[0]
        parts = ["CALL", call_name, f"({', '.join(arg_parts)})"]
        return " ".join(parts), tuple(params)