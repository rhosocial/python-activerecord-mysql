# src/rhosocial/activerecord/backend/impl/mysql/mixins/set_operation.py
class MySQLSetOperationMixin:
    """MySQL set operation support (UNION, INTERSECT, EXCEPT)."""

    #: UNION/INTERSECT/EXCEPT and the trailing ORDER BY, LIMIT and FOR UPDATE
    #: clauses are independent members, each with its own probe.
    __capability_gate__ = False

    def supports_union(self) -> bool:
        """UNION is supported."""
        return True

    def supports_union_all(self) -> bool:
        """UNION ALL is supported."""
        return True

    def supports_intersect(self) -> bool:
        """INTERSECT is supported since MySQL 8.0.31."""
        return self.version_at_least((8, 0, 31))

    def supports_except(self) -> bool:
        """EXCEPT is supported since MySQL 8.0.31."""
        return self.version_at_least((8, 0, 31))

    def supports_set_operation_order_by(self) -> bool:
        """A trailing ORDER BY applies to the whole compound result."""
        return True

    def supports_set_operation_limit_offset(self) -> bool:
        """A trailing LIMIT/OFFSET applies to the whole compound result."""
        return True

    def supports_set_operation_for_update(self) -> bool:
        """A locking clause is not a compound-query clause.

        MySQL refuses ``FOR UPDATE`` / ``LOCK IN SHARE MODE`` for a query that
        takes part in a ``UNION``: the clause belongs to one ``SELECT``, not to
        the combined result. Advertising True let the compound formatter format
        a clause the server rejects, so it answers False and a locked arm is
        refused by name.
        """
        return False

    def supports_set_operation_parenthesized_arms(self) -> bool:
        """Parenthesised query expressions arrived with MySQL 8.0.22.

        A branch that needs its own ``ORDER BY`` / ``LIMIT`` is written
        ``(SELECT ... ORDER BY ... LIMIT ...) UNION ...``; before 8.0.22 that
        shape is a syntax error, so an arm carrying its own trailing clause is
        refused on older servers instead of formatted.
        """
        return self.version_at_least((8, 0, 22))
