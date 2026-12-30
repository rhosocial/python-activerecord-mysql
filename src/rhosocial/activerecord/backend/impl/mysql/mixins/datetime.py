# src/rhosocial/activerecord/backend/impl/mysql/mixins/datetime.py
from typing import TYPE_CHECKING, Tuple

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError

if TYPE_CHECKING:
    from rhosocial.activerecord.backend.expression.functions.datetime import (
        DateTruncExpression,
        DatetimeAddExpression,
        DatetimeDiffExpression,
        DatetimeSubtractExpression,
        IntervalExpression,
        SecondsBetweenExpression,
    )


class MySQLDateTimeMixin:
    """MySQL datetime formatting and interval operations."""

    #: A formatter aggregate with no switches of its own; the datetime
    #: domain's probes live in core and each answers its own question.
    __capability_kind__ = "container"

    def format_date_trunc_expression(self, expr: "DateTruncExpression") -> Tuple[str, Tuple]:
        source_sql, source_params = expr.source.to_sql()
        field = expr.field.value.upper()
        sql = f"CAST(DATE_FORMAT({source_sql}, {self.p()}) AS DATETIME)"
        formats = {
            "YEAR": "%Y-01-01 00:00:00",
            "MONTH": "%Y-%m-01 00:00:00",
            "DAY": "%Y-%m-%d 00:00:00",
            "HOUR": "%Y-%m-%d %H:00:00",
            "MINUTE": "%Y-%m-%d %H:%i:00",
            "SECOND": "%Y-%m-%d %H:%i:%s",
        }
        if field not in formats:
            raise UnsupportedFeatureError(self.name, f"date_trunc({expr.field.value})")
        return self.apply_alias(sql, source_params + (formats[field],), expr)

    def format_interval_expression(self, expr: "IntervalExpression") -> Tuple[str, Tuple]:
        sql = f"INTERVAL {self.p()} {expr.unit.value.upper()}"
        return self.apply_alias(sql, (expr.value,), expr)

    def format_datetime_add_expression(self, expr: "DatetimeAddExpression") -> Tuple[str, Tuple]:
        source_sql, source_params = expr.source.to_sql()
        interval_sql, interval_params = expr.interval.to_sql()
        sql = f"DATE_ADD({source_sql}, {interval_sql})"
        return self.apply_alias(sql, source_params + interval_params, expr)

    def format_datetime_subtract_expression(self, expr: "DatetimeSubtractExpression") -> Tuple[str, Tuple]:
        source_sql, source_params = expr.source.to_sql()
        interval_sql, interval_params = expr.interval.to_sql()
        sql = f"DATE_SUB({source_sql}, {interval_sql})"
        return self.apply_alias(sql, source_params + interval_params, expr)

    def format_datetime_diff_expression(self, expr: "DatetimeDiffExpression") -> Tuple[str, Tuple]:
        start_sql, start_params = expr.start.to_sql()
        end_sql, end_params = expr.end.to_sql()
        sql = f"TIMESTAMPDIFF({expr.unit.value.upper()}, {start_sql}, {end_sql})"
        return self.apply_alias(sql, start_params + end_params, expr)

    def format_seconds_between_expression(self, expr: "SecondsBetweenExpression") -> Tuple[str, Tuple]:
        """Format signed, fractional seconds between two instants.

        ``TIMESTAMPDIFF(MICROSECOND, ...)`` counts ``end - start`` in
        microseconds and keeps the sign: it is negative when ``end`` precedes
        ``start``. Dividing by one million turns that count into seconds, and
        MySQL's ``/`` is not integer division, so the sub-second part survives.

        The formatting writes ``start`` first, so its parameters are collected
        first as well -- bind order follows the SQL, not the constructor's
        argument order.
        """
        start_sql, start_params = expr.start.to_sql()
        end_sql, end_params = expr.end.to_sql()
        sql = f"(TIMESTAMPDIFF(MICROSECOND, {start_sql}, {end_sql}) / 1000000)"
        return self.apply_alias(sql, start_params + end_params, expr)
