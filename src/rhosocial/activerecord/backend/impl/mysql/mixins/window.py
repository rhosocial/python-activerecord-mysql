# src/rhosocial/activerecord/backend/impl/mysql/mixins/window.py
class MySQLWindowMixin:
    """MySQL window function support."""

    #: Window functions and the frame clause are two independent members, each
    #: with its own probe.
    __capability_gate__ = False

    def supports_window_functions(self) -> bool:
        """Window functions are supported since MySQL 8.0.0."""
        return self.version_at_least((8, 0, 0))

    def supports_window_frame_clause(self) -> bool:
        """Whether window frame clauses (ROWS/RANGE) are supported, since MySQL 8.0.0."""
        return self.version_at_least((8, 0, 0))
