# src/rhosocial/activerecord/backend/impl/mysql/mixins/dql.py


class MySQLDQLMixin:
    """MySQL DQL (Data Query Language) formatting support."""

    def supports_having_without_group_by(self) -> bool:
        """MySQL allows HAVING without GROUP BY (the whole result is one group)."""
        return True

    #: FETCH WITH TIES, NULLS FIRST/LAST and FOR UPDATE are separate query
    #: capabilities, each answered by its own probe.
    __capability_gate__ = False

    def supports_for_update(self) -> bool:
        """Whether FOR UPDATE clause is supported in SELECT statements."""
        return True

    def supports_fetch_with_ties(self) -> bool:
        """MySQL does not support FETCH ... WITH TIES."""
        return False

    def supports_nulls_first_last(self) -> bool:
        """MySQL does not support explicit NULLS FIRST/LAST ordering."""
        return False
