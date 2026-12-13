# src/rhosocial/activerecord/backend/impl/mysql/mixins/join.py
class MySQLJoinMixin:
    """MySQL join type support."""

    #: LATERAL, RIGHT and STRAIGHT_JOIN are independent join forms, each
    #: answered by its own probe.
    __capability_gate__ = False

    def supports_lateral_join(self) -> bool:
        """Whether LATERAL joins are supported."""
        return self.version_at_least((8, 0, 14))

    def supports_right_join(self) -> bool:
        """RIGHT JOIN is supported."""
        return True

    def supports_straight_join(self) -> bool:
        """MySQL-specific STRAIGHT_JOIN is supported."""
        return True
