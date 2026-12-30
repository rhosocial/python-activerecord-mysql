# src/rhosocial/activerecord/backend/impl/mysql/explain/types.py
"""MySQL-specific EXPLAIN result types.

MySQL answers ``EXPLAIN`` in three shapes, and one result type covers all of
them:

* the default **tabular** report, whose 12 fixed columns are ``id,
  select_type, table, partitions, type, possible_keys, key, key_len, ref,
  rows, filtered, Extra`` -- parsed into :class:`MySQLExplainRow`;
* ``FORMAT=JSON``, a single ``EXPLAIN`` cell holding a JSON document -- parsed
  into ``MySQLExplainJsonPlan`` (see :mod:`.json_plan`) and exposed as
  :attr:`MySQLExplainResult.json_plan`;
* ``FORMAT=TREE``, the same single ``EXPLAIN`` cell holding one text plan with
  no column set at all -- kept as text in ``raw_rows`` only.

``plan_format`` records which of the three the server actually answered with.
"""

from typing import Any, ClassVar, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field

from rhosocial.activerecord.backend.errors import DatabaseError
from rhosocial.activerecord.backend.explain.types import BaseExplainResult
from rhosocial.activerecord.backend.explain.usage import IndexUsage

from .json_plan import MySQLExplainJsonPlan

#: Which of MySQL's three ``EXPLAIN`` output shapes a result holds.
MySQLExplainPlanFormat = Literal["tabular", "json", "tree"]


class MySQLExplainRow(BaseModel):
    """One row from MySQL's default tabular EXPLAIN output.

    Column semantics:
    - id           : SELECT identifier (query block number)
    - select_type  : Query type (SIMPLE, PRIMARY, SUBQUERY, DERIVED, ...)
    - table        : Table name or alias
    - partitions   : Matching partitions (NULL if not partitioned)
    - type         : Join/access type (ALL, index, range, ref, eq_ref, const, ...)
    - possible_keys: Indexes that *could* be used
    - key          : Index actually chosen by the optimizer
    - key_len      : Bytes used from the chosen index
    - ref          : Column(s) or constants compared against the index key
    - rows         : Estimated number of rows to examine
    - filtered     : Estimated percentage of rows to survive WHERE conditions
    - extra        : Additional information (e.g. "Using index", "Using filesort")
    """

    id: Optional[int] = None
    select_type: Optional[str] = None
    table: Optional[str] = None
    partitions: Optional[str] = None
    type: Optional[str] = None
    possible_keys: Optional[str] = None
    key: Optional[str] = None
    key_len: Optional[str] = None
    ref: Optional[str] = None
    rows: Optional[int] = None
    filtered: Optional[float] = None
    extra: Optional[str] = Field(None, alias="Extra")

    model_config = {"populate_by_name": True}


class MySQLExplainResult(BaseExplainResult):
    """MySQL EXPLAIN result, in whichever of the three shapes was answered.

    ``plan_format`` says which shape it is: ``"tabular"`` fills
    :attr:`rows`, ``"json"`` fills :attr:`json_plan` and leaves :attr:`rows`
    empty (the server returned one JSON cell, not 12 columns), and ``"tree"``
    leaves both empty because it is one text cell with no column set.

    Index-usage analysis shares the SQLite vocabulary
    (:class:`~rhosocial.activerecord.backend.explain.usage.IndexUsage`) for a
    consistent cross-backend API.
    """

    #: Column labels MySQL may use for its single-cell text plans.  Both the
    #: JSON document and the TREE report arrive as a one-row, one-column
    #: result whose column MySQL calls ``EXPLAIN``; ``ANALYZE`` is accepted
    #: because a driver or a future release may spell it that way.
    PLAN_TEXT_COLUMNS: ClassVar[Tuple[str, ...]] = ("EXPLAIN", "ANALYZE")

    rows: List[MySQLExplainRow] = Field(default_factory=list)
    json_plan: Optional[MySQLExplainJsonPlan] = None
    plan_format: MySQLExplainPlanFormat = "tabular"

    # ------------------------------------------------------------------
    # Result construction
    # ------------------------------------------------------------------

    @classmethod
    def from_raw_rows(
        cls,
        raw_rows: List[Dict[str, Any]],
        sql: str,
        duration: float,
    ) -> "MySQLExplainResult":
        """Create the typed result from what ``fetch_all()`` returned.

        Detection uses the row shape, never the SQL alone:

        * exactly one row, exactly one key named case-insensitively ``EXPLAIN``
          or ``ANALYZE``, and a ``str`` value → that value is the plan text;
        * plan text whose first non-blank character is ``{`` → a JSON plan, read
          by :meth:`MySQLExplainJsonPlan.from_text`;
        * plan text but the SQL asked for ``FORMAT=JSON`` → :class:`DatabaseError`:
          the server accepted the request yet answered with something that is
          not a JSON object, so the caller must not silently receive an empty
          result;
        * any other plan text → ``"tree"``: one text cell, no columns to
          project;
        * no plan text → ``"tabular"``, one :class:`MySQLExplainRow` per row.

        Args:
            raw_rows: Rows as returned by the driver.
            sql: The EXPLAIN statement that was executed.
            duration: Elapsed time in seconds.

        Returns:
            The typed result, with ``plan_format`` set.

        Raises:
            DatabaseError: the JSON text is invalid, its root is not an object,
                a recognised schema fails validation, or ``FORMAT=JSON`` was
                requested and the answer is not JSON.
        """
        text = cls.extract_plan_text(raw_rows)

        if text is None:
            rows = [MySQLExplainRow(**raw_row) for raw_row in raw_rows]
            return cls(
                raw_rows=raw_rows,
                sql=sql,
                duration=duration,
                rows=rows,
                plan_format="tabular",
            )

        if text.lstrip().startswith("{"):
            plan = MySQLExplainJsonPlan.from_text(text)
            return cls(
                raw_rows=raw_rows,
                sql=sql,
                duration=duration,
                rows=[],
                json_plan=plan,
                plan_format="json",
            )

        if "FORMAT=JSON" in "".join(sql.split()).upper():
            raise DatabaseError(
                "EXPLAIN FORMAT=JSON did not return a JSON object: the server's single "
                "plan cell starts with {!r}".format(text.lstrip()[:1])
            )

        return cls(
            raw_rows=raw_rows,
            sql=sql,
            duration=duration,
            rows=[],
            plan_format="tree",
        )

    @staticmethod
    def extract_plan_text(raw_rows: List[Dict[str, Any]]) -> Optional[str]:
        """Return the single-cell plan text, or ``None`` when rows are tabular.

        MySQL's JSON and TREE output both come back as one row with one
        column, ``EXPLAIN``, whose value is the whole plan as text.  Anything
        else -- several rows, several columns, a non-text value, or a blank
        value -- is the tabular report and yields ``None``.

        Args:
            raw_rows: Rows as returned by the driver.

        Returns:
            The plan text, or ``None``.
        """
        if len(raw_rows) != 1:
            return None

        row = raw_rows[0]
        if not isinstance(row, dict) or len(row) != 1:
            return None

        ((column, value),) = row.items()
        if not isinstance(column, str):
            return None
        if column.strip().upper() not in MySQLExplainResult.PLAN_TEXT_COLUMNS:
            return None
        if not isinstance(value, str):
            return None
        if not value.strip():
            return None
        return value

    # ------------------------------------------------------------------
    # Index-usage analysis
    # ------------------------------------------------------------------

    @staticmethod
    def analyze_row_index_usage(row: MySQLExplainRow) -> IndexUsage:
        """Classify the index usage of one EXPLAIN row.

        Rules (``type`` and ``key`` are compared case-insensitively):

        * missing or blank ``type`` → ``IndexUsage.UNKNOWN``
        * ``type == "ALL"`` → ``IndexUsage.FULL_SCAN``
        * ``extra`` is split on ``;`` into trimmed, case-insensitive tokens:
          ``Using index`` and ``Using index for group-by`` are covering
          tokens.  ``Using index for group-by`` is a loose index scan that
          retrieves all columns of a ``GROUP BY`` or ``DISTINCT`` query
          without extra table disk access, so it counts as covering.
          ``Using index condition`` (Index Condition Pushdown, still reads
          full rows) and ``Using index for skip scan`` are lookups unless a
          covering token is also present.  ``Using where``, ``Using
          filesort``, ``Using temporary`` and ``Using MRR`` do not affect
          coverage.
        * ``type == "index_merge"`` normally reports ``key`` as ``NULL``; it
          is an index access (``Using union(...)``, ``Using intersect(...)``,
          ``Using sort_union(...)``) and is a lookup unless a covering token
          is present.
        * for InnoDB tables (MySQL's default storage engine), ``type ==
          "index"`` with ``key == "PRIMARY"`` is covering even when ``Using
          index`` is absent: a user-defined primary key is the clustered
          index, which contains all table columns.  Non-InnoDB tables are
          not clustered and can still need a row lookup with this access
          type.
        * otherwise a row without a chosen ``key`` → ``IndexUsage.FULL_SCAN``
          and a row with a ``key`` → ``IndexUsage.INDEX_WITH_LOOKUP``.

        Returns the shared :class:`IndexUsage` member that matches:
        ``IndexUsage.FULL_SCAN``, ``IndexUsage.INDEX_WITH_LOOKUP``,
        ``IndexUsage.COVERING_INDEX``, or ``IndexUsage.UNKNOWN``.
        """
        if row.type is None or not row.type.strip():
            return IndexUsage.UNKNOWN

        access_type = row.type.strip().upper()

        if access_type == "ALL":
            return IndexUsage.FULL_SCAN

        extra_tokens = {
            token.strip().lower()
            for token in (row.extra or "").split(";")
            if token.strip()
        }
        covering_tokens = {"using index", "using index for group-by"}
        has_covering_token = bool(extra_tokens & covering_tokens)

        index_merge_prefixes = ("using union", "using intersect", "using sort_union")
        has_index_merge_token = any(
            token == prefix or token.startswith(prefix + "(")
            for token in extra_tokens
            for prefix in index_merge_prefixes
        )
        is_index_merge = access_type == "INDEX_MERGE" or has_index_merge_token

        key = row.key.strip() if row.key else None

        if has_covering_token and (key or is_index_merge):
            return IndexUsage.COVERING_INDEX

        if not key:
            if is_index_merge:
                return IndexUsage.INDEX_WITH_LOOKUP
            return IndexUsage.FULL_SCAN

        if access_type == "INDEX" and key.upper() == "PRIMARY":
            return IndexUsage.COVERING_INDEX

        return IndexUsage.INDEX_WITH_LOOKUP

    def analyze_index_usage(self) -> IndexUsage:
        """Analyse index usage from whichever plan shape this result holds.

        :attr:`json_plan` wins when it is set: the JSON document states the
        access of every base table explicitly, while the tabular report is a
        projection the driver may have handed back in another shape.  The JSON
        aggregation is documented on ``MySQLExplainJsonPlan.analyze_index_usage``
        and is deliberately more conservative than the tabular one.

        Otherwise the tabular algorithm applies unchanged: each row carrying a
        ``type`` is classified independently with :meth:`analyze_row_index_usage`
        and rows without a ``type`` are ignored.  Joins and subqueries produce
        multiple rows, so the result is aggregated deterministically over all
        meaningful rows:

        * no meaningful rows → ``IndexUsage.UNKNOWN`` (this includes a TREE
          result, whose single text cell has no per-table rows to classify)
        * any row is a full table scan → ``IndexUsage.FULL_SCAN``
        * else any row needs a table lookup → ``IndexUsage.INDEX_WITH_LOOKUP``
        * else every meaningful row is covered by an index →
          ``IndexUsage.COVERING_INDEX``

        The aggregation is worst-case-first: ``IndexUsage.FULL_SCAN``
        describes the plan when any joined table is fully scanned, and
        ``IndexUsage.COVERING_INDEX`` requires every meaningful row to be
        covered.

        Returns the shared :class:`IndexUsage` member that matches:
        ``IndexUsage.FULL_SCAN``, ``IndexUsage.INDEX_WITH_LOOKUP``,
        ``IndexUsage.COVERING_INDEX``, or ``IndexUsage.UNKNOWN``.
        """
        if self.json_plan is not None:
            return self.json_plan.analyze_index_usage()

        usages = {
            self.analyze_row_index_usage(row)
            for row in self.rows
        }
        usages.discard(IndexUsage.UNKNOWN)

        if not usages:
            return IndexUsage.UNKNOWN
        if IndexUsage.FULL_SCAN in usages:
            return IndexUsage.FULL_SCAN
        if IndexUsage.INDEX_WITH_LOOKUP in usages:
            return IndexUsage.INDEX_WITH_LOOKUP
        return IndexUsage.COVERING_INDEX

    @property
    def is_full_scan(self) -> bool:
        """``True`` when the plan contains a full table scan."""
        return self.analyze_index_usage().is_full_scan

    @property
    def is_index_used(self) -> bool:
        """``True`` when the plan uses an index without any full scan."""
        return self.analyze_index_usage().is_index_used

    @property
    def is_covering_index(self) -> bool:
        """``True`` when the plan is covered by an index everywhere."""
        return self.analyze_index_usage().is_covering_index
