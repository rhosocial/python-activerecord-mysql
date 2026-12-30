# src/rhosocial/activerecord/backend/impl/mysql/explain/json_plan.py
"""Structured ``EXPLAIN FORMAT=JSON`` plan models.

MySQL's JSON output comes in two schema families that do not share property
names:

* the **legacy** family, whose root is ``query_block`` (MySQL 5.6.5 through
  9.x).  Its table nodes spell the chosen index as ``key`` and mark a covering
  read with ``using_index``;
* the ``json_schema_version`` family, observed as ``2.1`` on MySQL 26.10,
  whose root is ``query`` / ``query_plan``.  Its table nodes spell the chosen
  index as ``index_name`` and state coverage explicitly in ``covering``.

The 8.4 manual documents the legacy property names only, so nothing here is
gated on the *server* version: the document declares its own schema through
``json_schema_version``, and a version this module does not know is reported as
``unsupported`` -- never read with guessed property names.

Both readers walk the document generically: every dict and every list is
visited in depth-first order, so a wrapper MySQL introduces later cannot hide a
table from the walk.  Classification is a per-node decision followed by a
deliberately conservative plan-level aggregation (see
:meth:`MySQLExplainJsonPlan.analyze_index_usage`).
"""

import json
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, Field, ValidationError

from rhosocial.activerecord.backend.errors import DatabaseError
from rhosocial.activerecord.backend.explain.usage import IndexUsage

NumberOrText = Union[str, float]


class MySQLExplainJsonCostInfo(BaseModel):
    """The ``cost_info`` block of a plan node.

    MySQL serialises costs both ways: as strings (``"4.55"``) in some releases
    and as JSON numbers in others, so every field accepts either form and is
    left un-normalised.  Unknown cost properties are preserved in
    ``model_extra`` rather than dropped.
    """

    query_cost: Optional[NumberOrText] = None
    read_cost: Optional[NumberOrText] = None
    eval_cost: Optional[NumberOrText] = None
    prefix_cost: Optional[NumberOrText] = None
    data_read_per_join: Optional[NumberOrText] = None
    sort_cost: Optional[NumberOrText] = None

    model_config = {"extra": "allow"}


class MySQLExplainJsonTableAccess(BaseModel):
    """One real base-table access flattened out of a JSON plan.

    ``schema`` is the discriminator.  A ``legacy`` node speaks the
    ``query_block`` property names, a ``modern`` node speaks the
    ``json_schema_version`` ones; both groups of fields live on this single
    model because they are two spellings of one fact -- how one base table is
    read -- and a caller that only wants the verdict never needs to know which
    family produced it.

    Every model in this module is declared ``extra="allow"``: a property this
    module has never seen stays in ``model_extra`` and is never consulted for
    classification.  A future MySQL release that adds a property therefore
    cannot change a verdict by accident, and cannot break parsing either.

    ``schema`` is this model's discriminator, so a raw node that happens to
    spell its own database schema with that name has the value dropped.
    """

    schema: Literal["legacy", "modern"]

    # --- legacy family (root ``query_block``) ---------------------------
    select_id: Optional[Union[int, str]] = None
    table_name: Optional[str] = None
    access_type: Optional[str] = None
    possible_keys: Optional[Union[str, List[str]]] = None
    #: A single index name, or -- for ``index_merge`` -- every merged index.
    key: Optional[Union[str, List[str]]] = None
    used_key_parts: Optional[List[str]] = None
    key_length: Optional[Union[str, int]] = None
    ref: Optional[Any] = None
    rows_examined_per_scan: Optional[int] = None
    rows_produced_per_join: Optional[int] = None
    filtered: Optional[NumberOrText] = None
    using_index: Optional[bool] = None
    using_index_condition: Optional[bool] = None
    using_index_for_group_by: Optional[bool] = None
    using_index_for_skip_scan: Optional[bool] = None
    using_filesort: Optional[bool] = None
    using_temporary_table: Optional[bool] = None
    using_join_buffer: Optional[Any] = None
    attached_condition: Optional[Any] = None
    message: Optional[str] = None
    used_columns: Optional[List[str]] = None
    first_match: Optional[str] = None
    cost_info: Optional[MySQLExplainJsonCostInfo] = None

    # --- modern family (root ``query`` / ``query_plan``) ----------------
    covering: Optional[bool] = None
    index_name: Optional[str] = None
    index_access_type: Optional[str] = None
    key_columns: Optional[List[str]] = None
    estimated_rows: Optional[Union[str, int, float]] = None
    estimated_total_cost: Optional[NumberOrText] = None
    estimated_first_row_cost: Optional[NumberOrText] = None
    lookup_condition: Optional[Any] = None
    lookup_references: Optional[Any] = None
    ranges: Optional[Any] = None
    condition: Optional[Any] = None
    filter_columns: Optional[Any] = None
    join_type: Optional[str] = None
    join_algorithm: Optional[str] = None
    join_columns: Optional[Any] = None
    hash_condition: Optional[Any] = None
    operation: Optional[str] = None
    heading: Optional[str] = None
    temp_table: Optional[Any] = None
    deduplication: Optional[Any] = None
    sort_fields: Optional[Any] = None
    subquery: Optional[Any] = None
    dependent: Optional[bool] = None
    subquery_location: Optional[Any] = None
    union: Optional[Any] = None

    model_config = {"extra": "allow", "populate_by_name": True}

    # ------------------------------------------------------------------
    # Reported index names
    # ------------------------------------------------------------------

    def key_names(self) -> List[str]:
        """Return the index names this node reports, in reported order.

        Legacy nodes report the chosen index in ``key``: one name for every
        access type except ``index_merge``, which names every merged index.
        Modern nodes report it in ``index_name``.  Blank names are dropped and
        surrounding whitespace is trimmed; a name is never lower-cased, so
        ``is_primary_key()`` can compare it case-insensitively itself.
        """
        if self.schema == "modern":
            if isinstance(self.index_name, str) and self.index_name.strip():
                return [self.index_name.strip()]
            return []

        reported = self.key
        if isinstance(reported, str):
            candidates: List[Any] = [reported]
        elif isinstance(reported, list):
            candidates = reported
        else:
            return []
        return [
            name.strip() for name in candidates if isinstance(name, str) and name.strip()
        ]

    def is_primary_key(self) -> bool:
        """Whether the node reads exactly one index and that index is ``PRIMARY``.

        A merged read that happens to include ``PRIMARY`` among several indexes
        is not a primary-key access, so the count must be exactly one.
        """
        names = self.key_names()
        return len(names) == 1 and names[0].upper() == "PRIMARY"

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------

    def analyze_index_usage(self) -> IndexUsage:
        """Classify the access recorded on this node.

        **Legacy rules**, first match wins:

        1. blank ``access_type`` → ``UNKNOWN`` (nothing was recorded);
        2. ``access_type == "ALL"`` → ``FULL_SCAN``, even when a ``key`` is
           present: the server also lists candidate keys it did not use;
        3. ``using_index is True`` → ``COVERING_INDEX`` (the classic covering
           marker);
        4. ``using_index_for_group_by is True`` → ``COVERING_INDEX``; a loose
           index scan retrieves every ``GROUP BY`` / ``DISTINCT`` column from
           the index, so no row is read;
        5. ``access_type == "index"`` with :meth:`is_primary_key` and
           ``using_index is not False`` → ``COVERING_INDEX``: on InnoDB, MySQL's
           default storage engine, a user-defined primary key is the clustered
           index and contains every column.  An explicit
           ``using_index: false`` still overrides the rule;
        6. ``access_type == "INDEX_MERGE"`` → ``INDEX_WITH_LOOKUP``, decided by
           the access type rather than by ``key`` presence;
        7. ``using_index_condition is True`` → ``INDEX_WITH_LOOKUP``: Index
           Condition Pushdown still reads full rows;
        8. ``using_index_for_skip_scan is True`` → ``INDEX_WITH_LOOKUP``;
        9. a non-empty :meth:`key_names` → ``INDEX_WITH_LOOKUP``;
        10. otherwise → ``FULL_SCAN``.

        ``using_filesort`` and ``using_temporary_table`` never influence the
        verdict, whether they are set on the table node or on an enclosing
        wrapper.

        **Modern rules**, first match wins (the family has its own vocabulary,
        so nothing is shared with the legacy list):

        1. blank ``access_type`` → ``UNKNOWN``;
        2. ``"table"`` → ``FULL_SCAN``;
        3. ``"index"`` / ``"index_merge"`` → ``covering is True`` is
           ``COVERING_INDEX``, ``covering is False`` is ``INDEX_WITH_LOOKUP``
           and ``covering is None`` is ``UNKNOWN``: the flag is the schema's own
           statement and is never re-derived;
        4. anything else, including an access type this module has never seen →
           ``UNKNOWN``.

        Coverage is never inferred from a ``used_columns`` subset (legacy) or a
        ``key_columns`` list (modern): an InnoDB secondary index implicitly
        appends the primary key, so a narrow column list does not prove that no
        row lookup happens.

        A legacy node with a non-blank ``access_type`` is never ``UNKNOWN``:
        that family has no "unrecognised access" bucket and rule 10 settles it.
        Only a modern node can be ``UNKNOWN`` because MySQL said nothing.

        Returns the shared :class:`~rhosocial.activerecord.backend.explain.usage.IndexUsage`
        member.
        """
        if self.schema == "legacy":
            return self._legacy_index_usage()
        return self._modern_index_usage()

    def _legacy_index_usage(self) -> IndexUsage:
        """Apply the legacy rule list documented on :meth:`analyze_index_usage`."""
        if not isinstance(self.access_type, str) or not self.access_type.strip():
            return IndexUsage.UNKNOWN

        access_type = self.access_type.strip().upper()

        if access_type == "ALL":
            return IndexUsage.FULL_SCAN

        if self.using_index is True:
            return IndexUsage.COVERING_INDEX

        if self.using_index_for_group_by is True:
            return IndexUsage.COVERING_INDEX

        if (
            access_type == "INDEX"
            and self.is_primary_key()
            and self.using_index is not False
        ):
            return IndexUsage.COVERING_INDEX

        if access_type == "INDEX_MERGE":
            return IndexUsage.INDEX_WITH_LOOKUP

        if self.using_index_condition is True:
            return IndexUsage.INDEX_WITH_LOOKUP

        if self.using_index_for_skip_scan is True:
            return IndexUsage.INDEX_WITH_LOOKUP

        if self.key_names():
            return IndexUsage.INDEX_WITH_LOOKUP

        return IndexUsage.FULL_SCAN

    def _modern_index_usage(self) -> IndexUsage:
        """Apply the modern rule list documented on :meth:`analyze_index_usage`."""
        if not isinstance(self.access_type, str) or not self.access_type.strip():
            return IndexUsage.UNKNOWN

        access_type = self.access_type.strip().lower()

        if access_type == "table":
            return IndexUsage.FULL_SCAN

        if access_type in ("index", "index_merge"):
            if self.covering is True:
                return IndexUsage.COVERING_INDEX
            if self.covering is False:
                return IndexUsage.INDEX_WITH_LOOKUP
            return IndexUsage.UNKNOWN

        return IndexUsage.UNKNOWN


class MySQLExplainJsonPlan(BaseModel):
    """A parsed ``EXPLAIN FORMAT=JSON`` document.

    ``schema`` says which family the document speaks, ``supported`` whether this
    module can read it at all, ``tables`` the real base-table accesses it
    collected and ``raw_plan`` the parsed document unchanged, for callers that
    need a property this model does not project.

    An unrecognised ``json_schema_version`` yields ``supported is False`` with
    no tables: the property names of a schema this module has never seen are
    unknown, and guessing them would invent a verdict.
    """

    schema: Literal["legacy", "modern", "unsupported"]
    supported: bool
    schema_version: Optional[str] = None
    tables: List[MySQLExplainJsonTableAccess] = Field(default_factory=list)
    raw_plan: Dict[str, Any] = Field(default_factory=dict)

    model_config = {"extra": "allow"}

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------

    @classmethod
    def from_text(cls, text: str) -> "MySQLExplainJsonPlan":
        """Parse the JSON text MySQL returns in its single ``EXPLAIN`` cell.

        Args:
            text: The string value of the ``EXPLAIN`` column.

        Returns:
            The parsed plan.

        Raises:
            DatabaseError: the text is not valid JSON (chained to the decoder
                error), its root is not a JSON object, or a recognised document
                fails model validation.
        """
        try:
            document = json.loads(text)
        except (TypeError, ValueError) as exc:
            raise DatabaseError(
                "EXPLAIN FORMAT=JSON returned text that is not valid JSON: {}".format(exc)
            ) from exc
        return cls.from_document(document)

    @classmethod
    def from_document(cls, document: Any) -> "MySQLExplainJsonPlan":
        """Read an already-parsed JSON document.

        Dispatch is on what the document says about itself:

        * ``json_schema_version`` with major version 2 → the modern reader;
        * any other explicit ``json_schema_version`` → ``unsupported``, with no
          tables, because this module cannot read property names it does not
          know;
        * no version but a root ``query_block`` → the legacy reader;
        * neither → :class:`DatabaseError`, since no reader can be chosen.

        Raises:
            DatabaseError: the root is not an object, neither schema marker is
                present, or model validation fails.  The original error is
                chained.
        """
        if not isinstance(document, dict):
            raise DatabaseError(
                "EXPLAIN FORMAT=JSON returned a JSON {} as its root, not an object".format(
                    type(document).__name__
                )
            )

        version = cls.schema_version_of(document)
        if version is not None and not cls.is_modern_schema_version(version):
            return cls(
                schema="unsupported",
                supported=False,
                schema_version=version,
                tables=[],
                raw_plan=document,
                **cls.extra_properties_of(document, ("json_schema_version",)),
            )

        if version is not None:
            reader: Union[
                MySQLExplainJsonModernPlanReader, MySQLExplainJsonLegacyPlanReader
            ] = MySQLExplainJsonModernPlanReader(document)
        elif "query_block" in document:
            reader = MySQLExplainJsonLegacyPlanReader(document)
        else:
            raise DatabaseError(
                "EXPLAIN FORMAT=JSON document declares neither json_schema_version "
                "nor query_block, so its plan schema is unrecognised"
            )

        try:
            return reader.read()
        except ValidationError as exc:
            raise DatabaseError(
                "EXPLAIN FORMAT=JSON plan failed validation: {}".format(exc)
            ) from exc

    # ------------------------------------------------------------------
    # Schema markers
    # ------------------------------------------------------------------

    @classmethod
    def extra_properties_of(
        cls, document: Dict[str, Any], structural_keys: Tuple[str, ...]
    ) -> Dict[str, Any]:
        """Return the document properties that are not part of the plan itself.

        A reader passes these to the model so they land in ``model_extra`` and
        stay reachable, instead of being dropped on the way in.  Declared plan
        fields are excluded (they are set explicitly from the document) as are
        *structural_keys*, the root properties the reader interprets.

        Args:
            document: The parsed JSON document.
            structural_keys: Root properties the reader reads itself.

        Returns:
            The remaining properties, unchanged.
        """
        return {
            key: value
            for key, value in document.items()
            if key not in cls.model_fields and key not in structural_keys
        }

    @staticmethod
    def schema_version_of(document: Dict[str, Any]) -> Optional[str]:
        """Return the document's ``json_schema_version`` as text, or ``None``.

        MySQL may serialise the version as a string (``"2.1"``) or as a JSON
        number (``2.1``); both are normalised to text so ``2``, ``2.0`` and
        ``"2.1"`` compare the same way.  A blank value counts as absent, and a
        JSON boolean is never a version.
        """
        raw = document.get("json_schema_version")
        if raw is None or isinstance(raw, bool):
            return None
        if isinstance(raw, str):
            text = raw.strip()
            return text or None
        if isinstance(raw, (int, float)):
            return str(raw)
        return None

    @staticmethod
    def is_modern_schema_version(version: str) -> bool:
        """Whether *version* names the ``json_schema_version`` 2.x family.

        Only the major number is compared: the value observed on MySQL 26.10 is
        ``2.1``, and any later 2.x document is read by the same reader.  The
        server version is deliberately not consulted -- the 8.4 manual documents
        the legacy property names while a server of any version may speak this
        family.
        """
        major = version.split(".", 1)[0].strip()
        return major == "2"

    # ------------------------------------------------------------------
    # Plan-level verdict
    # ------------------------------------------------------------------

    def analyze_index_usage(self) -> IndexUsage:
        """Aggregate the per-node verdicts over every collected base table.

        This aggregation is deliberately *more conservative* than the tabular
        one, which discards ``UNKNOWN`` rows before deciding:

        * ``supported is False`` (unrecognised schema) → ``UNKNOWN``;
        * no collected tables → ``UNKNOWN``: a plan that reads no base table
          made no statement about index usage (``SELECT 1``);
        * any node is ``FULL_SCAN`` → ``FULL_SCAN``;
        * else any node is ``UNKNOWN`` → ``UNKNOWN``;
        * else any node is ``INDEX_WITH_LOOKUP`` → ``INDEX_WITH_LOOKUP``;
        * else ``COVERING_INDEX``.

        ``UNKNOWN`` outranks ``INDEX_WITH_LOOKUP`` here because the node this
        module could not classify may be the full scan or the lookup that
        decides the plan; the JSON path never claims a verdict it could not
        read.  The cost is that a plan with one unreadable node and one covering
        node reports ``UNKNOWN`` rather than ``COVERING_INDEX``.

        Returns the shared :class:`~rhosocial.activerecord.backend.explain.usage.IndexUsage`
        member.
        """
        if not self.supported or not self.tables:
            return IndexUsage.UNKNOWN

        usages = {table.analyze_index_usage() for table in self.tables}

        if IndexUsage.FULL_SCAN in usages:
            return IndexUsage.FULL_SCAN
        if IndexUsage.UNKNOWN in usages:
            return IndexUsage.UNKNOWN
        if IndexUsage.INDEX_WITH_LOOKUP in usages:
            return IndexUsage.INDEX_WITH_LOOKUP
        return IndexUsage.COVERING_INDEX


class MySQLExplainJsonLegacyPlanReader:
    """Reader for the legacy ``query_block`` JSON schema (5.6.5 through 9.x).

    The walk is generic depth-first over dicts and lists, carrying the
    enclosing ``query_block.select_id`` with it.  A table is collected whenever
    a dict has a ``table`` key whose value is a dict with a non-blank
    ``access_type``; everything else is only a wrapper and is descended into.

    Wrappers this walk is known to meet -- the generic walk handles them and any
    wrapper added later without needing to be named here:
    ``nested_loop``, ``ordering_operation``, ``grouping_operation``,
    ``duplicates_removal``, ``select_list_subqueries``, ``having_subqueries``,
    ``order_by_subqueries``, ``group_by_subqueries``,
    ``optimized_away_subqueries``, ``update_value_subqueries``, ``subqueries``
    and ``materialized_from_subquery``.

    What the walk deliberately does *not* collect:

    * synthetic nodes, whose ``table_name`` starts with ``<`` (``<union1,2>``,
      ``<derived2>``, ``<subquery2>``): they stand for a plan fragment, not a
      base table;
    * nodes with ``materialized_from_subquery``: the node names the materialised
      result, and the walk descends into the subquery to find the base tables it
      reads instead;
    * ``union_result`` itself: it has no ``access_type``, and its
      ``query_specifications[*].query_block`` entries are reached by the walk;
    * message-only nodes such as ``{"message": "No tables used"}``: they carry no
      ``access_type``, so there is nothing to classify.
    """

    def __init__(self, document: Dict[str, Any]) -> None:
        self._document = document

    #: Root properties this reader interprets; every other root property is
    #: passed to the plan model and kept in ``model_extra``.
    ROOT_KEYS = ("query_block", "json_schema_version")

    def read(self) -> MySQLExplainJsonPlan:
        """Return the plan for this document.

        Raises:
            pydantic.ValidationError: a table node does not fit the model.  The
                caller converts it into :class:`DatabaseError`.
        """
        return MySQLExplainJsonPlan(
            schema="legacy",
            supported=True,
            schema_version=None,
            tables=self.collect_tables(self._document),
            raw_plan=self._document,
            **MySQLExplainJsonPlan.extra_properties_of(self._document, self.ROOT_KEYS),
        )

    def collect_tables(
        self, node: Any, select_id: Optional[Union[int, str]] = None
    ) -> List[MySQLExplainJsonTableAccess]:
        """Collect every real base-table access under *node*.

        Args:
            node: The subtree to walk; the document root at the call from
                :meth:`read`.
            select_id: The enclosing ``query_block.select_id``, if already known.

        Returns:
            The table nodes in the order the walk meets them.
        """
        tables: List[MySQLExplainJsonTableAccess] = []
        self._walk(node, select_id, tables)
        return tables

    def _walk(
        self,
        node: Any,
        select_id: Optional[Union[int, str]],
        tables: List[MySQLExplainJsonTableAccess],
    ) -> None:
        """Visit *node* depth-first, appending table accesses to *tables*."""
        if isinstance(node, list):
            for item in node:
                self._walk(item, select_id, tables)
            return
        if not isinstance(node, dict):
            return

        block_select_id = select_id
        query_block = node.get("query_block")
        if isinstance(query_block, dict):
            block_select_id = query_block.get("select_id", select_id)

        table_node = node.get("table")
        if isinstance(table_node, dict):
            table = self._table_access(table_node, block_select_id)
            if table is not None:
                tables.append(table)

        for value in node.values():
            self._walk(value, block_select_id, tables)

    def _table_access(
        self, table_node: Dict[str, Any], select_id: Optional[Union[int, str]]
    ) -> Optional[MySQLExplainJsonTableAccess]:
        """Create one table node, or ``None`` when this dict is not a base table."""
        access_type = table_node.get("access_type")
        if not isinstance(access_type, str) or not access_type.strip():
            return None

        table_name = table_node.get("table_name")
        if isinstance(table_name, str) and table_name.strip().startswith("<"):
            return None

        if table_node.get("materialized_from_subquery") is not None:
            return None

        payload = dict(table_node)
        payload.pop("schema", None)
        payload["schema"] = "legacy"
        payload["select_id"] = select_id
        return MySQLExplainJsonTableAccess(**payload)


class MySQLExplainJsonModernPlanReader:
    """Reader for the ``json_schema_version`` 2.x JSON schema.

    The document is a plan tree: nodes carry an ``operation`` and, when they have
    children, an ``inputs`` list.  The walk is generic depth-first over dicts and
    lists, so ``inputs`` and any sibling list are visited without being named.

    A node is a base-table access when all of these hold:

    * ``table_name`` is a non-empty string that does not start with ``<`` --
      ``<temporary>`` and ``<union temporary>`` name plan fragments, and the walk
      descends into their ``inputs`` to find the base tables read into them;
    * ``access_type`` is not one of the wrapper kinds ``join``, ``sort``,
      ``filter``, ``aggregate``, ``materialize``, ``temp_table_aggregate`` and
      ``rows_fetched_before_execution``.  Those nodes describe a step, not a
      table, even when they name one.

    An access type this module has never seen is still collected: it classifies
    as ``UNKNOWN``, so a future plan cannot vanish from the result.
    """

    #: Wrapper access types, already upper-cased for case-insensitive comparison.
    WRAPPER_ACCESS_TYPES = frozenset(
        {
            "JOIN",
            "SORT",
            "FILTER",
            "AGGREGATE",
            "MATERIALIZE",
            "TEMP_TABLE_AGGREGATE",
            "ROWS_FETCHED_BEFORE_EXECUTION",
        }
    )

    def __init__(self, document: Dict[str, Any]) -> None:
        self._document = document

    #: Root properties this reader interprets; every other root property is
    #: passed to the plan model and kept in ``model_extra``.
    ROOT_KEYS = ("query", "json_schema_version")

    def read(self) -> MySQLExplainJsonPlan:
        """Return the plan for this document.

        Raises:
            pydantic.ValidationError: a table node does not fit the model.  The
                caller converts it into :class:`DatabaseError`.
        """
        return MySQLExplainJsonPlan(
            schema="modern",
            supported=True,
            schema_version=MySQLExplainJsonPlan.schema_version_of(self._document),
            tables=self.collect_tables(self._document),
            raw_plan=self._document,
            **MySQLExplainJsonPlan.extra_properties_of(self._document, self.ROOT_KEYS),
        )

    def collect_tables(self, node: Any) -> List[MySQLExplainJsonTableAccess]:
        """Collect every real base-table access under *node*.

        Args:
            node: The subtree to walk; the document root at the call from
                :meth:`read`.

        Returns:
            The table nodes in the order the walk meets them.
        """
        tables: List[MySQLExplainJsonTableAccess] = []
        self._walk(node, tables)
        return tables

    def _walk(
        self, node: Any, tables: List[MySQLExplainJsonTableAccess]
    ) -> None:
        """Visit *node* depth-first, appending table accesses to *tables*."""
        if isinstance(node, list):
            for item in node:
                self._walk(item, tables)
            return
        if not isinstance(node, dict):
            return

        table = self._table_access(node)
        if table is not None:
            tables.append(table)

        for value in node.values():
            self._walk(value, tables)

    def _table_access(
        self, node: Dict[str, Any]
    ) -> Optional[MySQLExplainJsonTableAccess]:
        """Create one table node, or ``None`` when this dict is not a base table."""
        access_type = node.get("access_type")
        if isinstance(access_type, str):
            if access_type.strip().upper() in self.WRAPPER_ACCESS_TYPES:
                return None

        table_name = node.get("table_name")
        if not isinstance(table_name, str) or not table_name.strip():
            return None
        if table_name.strip().startswith("<"):
            return None

        payload = dict(node)
        payload.pop("schema", None)
        payload["schema"] = "modern"
        return MySQLExplainJsonTableAccess(**payload)


__all__ = [
    "MySQLExplainJsonCostInfo",
    "MySQLExplainJsonLegacyPlanReader",
    "MySQLExplainJsonModernPlanReader",
    "MySQLExplainJsonPlan",
    "MySQLExplainJsonTableAccess",
]
