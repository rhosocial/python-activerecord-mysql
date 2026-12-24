# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/explain/test_explain_json_plan.py
"""Pure unit tests for structured ``EXPLAIN FORMAT=JSON`` parsing.

No database and no network are used: every plan is a handwritten JSON fixture
handed to ``MySQLExplainResult.from_raw_rows`` exactly as ``fetch_all()`` would
hand it over -- one row, one ``EXPLAIN`` cell, one JSON document.  Each
classification rule and each traversal decision is pinned by its own fixture.
"""

import json

import pytest

from rhosocial.activerecord.backend.errors import DatabaseError
from rhosocial.activerecord.backend.impl.mysql.explain import (
    IndexUsage,
    MySQLExplainJsonLegacyPlanReader,
    MySQLExplainJsonModernPlanReader,
    MySQLExplainJsonPlan,
    MySQLExplainResult,
    MySQLExplainRow,
)

_SQL_JSON = "EXPLAIN FORMAT=JSON SELECT * FROM orders"
_SQL_TREE = "EXPLAIN FORMAT=TREE SELECT * FROM orders"
_SQL_TABULAR = "EXPLAIN SELECT * FROM orders"


def _result(plan_text, sql=_SQL_JSON):
    """Return the typed result for one JSON plan cell."""
    return MySQLExplainResult.from_raw_rows([{"EXPLAIN": plan_text}], sql, 0.0)


def _plan(plan_text, sql=_SQL_JSON):
    """Return the parsed plan for one JSON plan cell."""
    return _result(plan_text, sql).json_plan


def _verdict(plan_text):
    """Return the plan-level verdict for one JSON plan cell."""
    return _plan(plan_text).analyze_index_usage()


# ---------------------------------------------------------------------------
# Legacy fixtures
# ---------------------------------------------------------------------------

LEGACY_ALL = """
{
  "query_block": {
    "select_id": 1,
    "cost_info": {"query_cost": "4.55"},
    "table": {
      "table_name": "orders",
      "access_type": "ALL",
      "possible_keys": ["idx_orders_status"],
      "rows_examined_per_scan": 4,
      "rows_produced_per_join": 4,
      "filtered": "100.00",
      "cost_info": {"read_cost": "0.55", "prefix_cost": "0.95", "data_read_per_join": "64"}
    }
  }
}
"""

LEGACY_COVERING = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "ref",
      "possible_keys": "idx_orders_status",
      "key": "idx_orders_status",
      "used_key_parts": ["status"],
      "key_length": "22",
      "ref": ["const"],
      "rows_examined_per_scan": 2,
      "rows_produced_per_join": 2,
      "filtered": "100.00",
      "using_index": true,
      "used_columns": ["id", "status"]
    }
  }
}
"""

LEGACY_NARROW_COLUMNS_LOOKUP = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "ref",
      "key": "idx_status",
      "used_key_parts": ["status"],
      "rows_examined_per_scan": 2,
      "rows_produced_per_join": 2,
      "filtered": "100.00",
      "used_columns": ["status"]
    }
  }
}
"""

LEGACY_GROUP_BY_COVERING = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "range",
      "key": "idx_status",
      "used_key_parts": ["status"],
      "rows_examined_per_scan": 2,
      "rows_produced_per_join": 2,
      "filtered": "100.00",
      "using_index_for_group_by": true,
      "used_columns": ["status"]
    }
  }
}
"""

LEGACY_ICP_LOOKUP = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "ref",
      "key": "idx_status",
      "used_key_parts": ["status"],
      "attached_condition": "(`orders`.`amount` > 10)",
      "using_index_condition": true,
      "used_columns": ["id", "status", "amount"]
    }
  }
}
"""

LEGACY_SKIP_SCAN_LOOKUP = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "range",
      "key": "idx_status",
      "used_key_parts": ["status"],
      "using_index_for_skip_scan": true,
      "used_columns": ["id", "status"]
    }
  }
}
"""

LEGACY_INDEX_MERGE_LOOKUP = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "index_merge",
      "possible_keys": ["idx_status", "idx_amount"],
      "key": ["idx_status", "idx_amount"],
      "used_key_parts": ["status", "amount"],
      "using_join_buffer": "union",
      "rows_examined_per_scan": 2,
      "used_columns": ["id", "status", "amount"]
    }
  }
}
"""

LEGACY_INDEX_MERGE_COVERING = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "index_merge",
      "key": ["idx_status", "idx_amount"],
      "using_index": true,
      "used_key_parts": ["status", "amount"],
      "used_columns": ["status", "amount"]
    }
  }
}
"""

LEGACY_INDEX_PRIMARY = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "index",
      "key": "PRIMARY",
      "used_key_parts": ["id"],
      "key_length": "4",
      "rows_examined_per_scan": 4,
      "used_columns": ["id"]
    }
  }
}
"""

LEGACY_INDEX_PRIMARY_NOT_USING_INDEX = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "index",
      "key": "PRIMARY",
      "used_key_parts": ["id"],
      "using_index": false,
      "used_columns": ["id", "status"]
    }
  }
}
"""

LEGACY_INDEX_OTHER_KEY = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "index",
      "key": "idx_status",
      "used_key_parts": ["status"],
      "rows_examined_per_scan": 4
    }
  }
}
"""

LEGACY_CONST_LOOKUP = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "const",
      "possible_keys": "PRIMARY",
      "key": "PRIMARY",
      "used_key_parts": ["id"],
      "ref": ["const"],
      "rows_examined_per_scan": 1,
      "rows_produced_per_join": 1,
      "filtered": "100.00"
    }
  }
}
"""

LEGACY_JOIN_COVERING_AND_ALL = """
{
  "query_block": {
    "select_id": 1,
    "nested_loop": [
      {
        "table": {
          "table_name": "orders",
          "access_type": "ALL",
          "rows_examined_per_scan": 4
        }
      },
      {
        "table": {
          "table_name": "items",
          "access_type": "ref",
          "key": "idx_items",
          "using_index": true,
          "used_columns": ["order_id", "sku"]
        }
      }
    ]
  }
}
"""

LEGACY_JOIN_COVERING_AND_LOOKUP = """
{
  "query_block": {
    "select_id": 1,
    "nested_loop": [
      {
        "table": {
          "table_name": "orders",
          "access_type": "ref",
          "key": "idx_orders",
          "using_index": true,
          "used_columns": ["id", "status"]
        }
      },
      {
        "table": {
          "table_name": "items",
          "access_type": "ref",
          "key": "idx_items",
          "rows_examined_per_scan": 2,
          "used_columns": ["id", "sku"]
        }
      }
    ]
  }
}
"""

LEGACY_JOIN_ALL_COVERING = """
{
  "query_block": {
    "select_id": 1,
    "nested_loop": [
      {
        "table": {
          "table_name": "orders",
          "access_type": "ref",
          "key": "idx_orders",
          "using_index": true,
          "used_columns": ["id", "status"]
        }
      },
      {
        "table": {
          "table_name": "items",
          "access_type": "index",
          "key": "PRIMARY",
          "used_key_parts": ["id"],
          "used_columns": ["id", "order_id", "sku"]
        }
      }
    ]
  }
}
"""

LEGACY_ORDERING_OPERATION = """
{
  "query_block": {
    "select_id": 1,
    "ordering_operation": {
      "using_filesort": true,
      "using_temporary_table": true,
      "nested_loop": [
        {
          "table": {
            "table_name": "orders",
            "access_type": "ref",
            "key": "idx_orders_status",
            "using_index": true,
            "used_columns": ["status"]
          }
        }
      ]
    }
  }
}
"""

LEGACY_GROUPING_OPERATION = """
{
  "query_block": {
    "select_id": 1,
    "cost_info": {"query_cost": "1.20"},
    "grouping_operation": {
      "using_filesort": false,
      "using_temporary_table": true,
      "nested_loop": [
        {
          "table": {
            "table_name": "orders",
            "access_type": "ref",
            "key": "idx_orders_status",
            "using_index": true,
            "used_columns": ["status"]
          }
        }
      ]
    }
  }
}
"""

LEGACY_DUPLICATES_REMOVAL = """
{
  "query_block": {
    "select_id": 1,
    "duplicates_removal": {
      "using_filesort": false,
      "using_temporary_table": true,
      "nested_loop": [
        {
          "table": {
            "table_name": "orders",
            "access_type": "ref",
            "key": "idx_orders_status",
            "using_index": true,
            "used_columns": ["status"]
          }
        }
      ]
    }
  }
}
"""

LEGACY_SELECT_LIST_SUBQUERY = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "ref",
      "key": "idx_orders_status",
      "using_index": true,
      "used_columns": ["status"]
    },
    "select_list_subqueries": [
      {
        "dependent": false,
        "cacheable": true,
        "query_block": {
          "select_id": 2,
          "table": {
            "table_name": "items",
            "access_type": "ref",
            "key": "idx_items_order_id",
            "using_index": true,
            "used_columns": ["order_id"]
          }
        }
      }
    ]
  }
}
"""

LEGACY_UNION_RESULT = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "<union1,2>",
      "access_type": "ref",
      "possible_keys": [],
      "key": "PRIMARY",
      "used_key_parts": [],
      "key_length": "0",
      "ref": [],
      "rows_examined_per_scan": 2,
      "rows_produced_per_join": 2,
      "filtered": "100.00"
    },
    "union_result": {
      "using_temporary_table": false,
      "query_specifications": [
        {
          "dependent": false,
          "cacheable": true,
          "query_block": {
            "select_id": 2,
            "table": {
              "table_name": "orders",
              "access_type": "ref",
              "key": "idx_orders_status",
              "using_index": true,
              "used_columns": ["status"]
            }
          }
        },
        {
          "dependent": false,
          "cacheable": true,
          "query_block": {
            "select_id": 3,
            "table": {
              "table_name": "items",
              "access_type": "ref",
              "key": "idx_items_sku",
              "using_index": true,
              "used_columns": ["sku"]
            }
          }
        }
      ]
    }
  }
}
"""

LEGACY_MATERIALIZED = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "<derived2>",
      "access_type": "ref",
      "key": "idx_derived_sku",
      "used_columns": ["sku"],
      "materialized_from_subquery": {
        "using_temporary_table": true,
        "dependent": false,
        "cacheable": true,
        "query_block": {
          "select_id": 2,
          "table": {
            "table_name": "items",
            "access_type": "ref",
            "key": "idx_items_sku",
            "using_index": true,
            "used_columns": ["sku"]
          }
        }
      }
    }
  }
}
"""

LEGACY_MESSAGE_ONLY = """
{"query_block": {"select_id": 1, "message": "No tables used"}}
"""

LEGACY_UNKNOWN_ACCESS_TYPE = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "quantum_seq_scan",
      "rows_examined_per_scan": 4
    }
  }
}
"""

LEGACY_FUTURE_PROPERTY = """
{
  "brand_new_root_property": {"hint": "ignore me"},
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "ref",
      "key": "idx_orders_status",
      "using_index": true,
      "used_columns": ["status"],
      "brand_new_property": {"nested": [1, 2]}
    }
  }
}
"""

LEGACY_MESSAGE_AND_COVERING = """
{
  "query_block": {
    "select_id": 1,
    "table": {
      "table_name": "orders",
      "access_type": "ref",
      "key": "idx_orders_status",
      "using_index": true,
      "message": "Using where"
    }
  }
}
"""


# ---------------------------------------------------------------------------
# Modern 2.x fixtures
# ---------------------------------------------------------------------------

MODERN_COVERING = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "operation": "select",
      "table_name": "orders",
      "access_type": "index",
      "index_name": "idx_orders_status",
      "index_access_type": "covering",
      "key_columns": ["status", "id"],
      "covering": true,
      "estimated_rows": 4,
      "estimated_total_cost": 0.25,
      "estimated_first_row_cost": 0.10,
      "cost_info": {"prefix_cost": "0.30"}
    }
  }
}
"""

MODERN_LOOKUP = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "operation": "select",
      "table_name": "orders",
      "access_type": "index",
      "index_name": "idx_orders_status",
      "key_columns": ["status"],
      "covering": false,
      "estimated_rows": 2,
      "lookup_condition": "(`orders`.`amount` > 10)",
      "lookup_references": ["id"]
    }
  }
}
"""

MODERN_INDEX_MERGE_NO_FLAG = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "table_name": "orders",
      "access_type": "index_merge",
      "index_name": "idx_status_plus_amount",
      "key_columns": ["status", "amount"]
    }
  }
}
"""

MODERN_TABLE_SCAN = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "operation": "select",
      "table_name": "orders",
      "access_type": "table",
      "estimated_rows": 4,
      "estimated_total_cost": 0.55,
      "covering": false
    }
  }
}
"""

MODERN_TEMPORARY_WRAPPER = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "operation": "aggregate",
      "access_type": "temp_table_aggregate",
      "table_name": "<temporary>",
      "temp_table": {"using_temporary_table": true},
      "inputs": [
        {
          "table_name": "orders",
          "access_type": "index",
          "index_name": "idx_orders_status",
          "covering": true,
          "key_columns": ["status"]
        }
      ]
    }
  }
}
"""

MODERN_JOIN_INPUTS = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "operation": "join",
      "access_type": "join",
      "join_type": "inner",
      "join_algorithm": "nested loop",
      "estimated_rows": 8,
      "inputs": [
        {
          "table_name": "orders",
          "access_type": "table",
          "estimated_rows": 4,
          "covering": false
        },
        {
          "table_name": "items",
          "access_type": "index",
          "index_name": "idx_items_order_id_sku",
          "key_columns": ["order_id", "sku"],
          "covering": true
        }
      ]
    }
  }
}
"""

MODERN_SELECT_ONE = """
{
  "json_schema_version": "2.1",
  "query": {"operation": "message", "message": "No tables used"}
}
"""

MODERN_UNKNOWN_ACCESS = """
{
  "json_schema_version": "2.1",
  "query": {
    "query_plan": {
      "table_name": "orders",
      "access_type": "spatial_scan",
      "covering": true
    }
  }
}
"""

MODERN_NUMERIC_VERSION = """
{
  "json_schema_version": 2.1,
  "query": {
    "query_plan": {
      "table_name": "orders",
      "access_type": "table"
    }
  }
}
"""

MODERN_VERSION_THREE = """
{
  "json_schema_version": "3.0",
  "query": {
    "query_plan": {
      "table_name": "orders",
      "access_type": "table",
      "covering": false
    }
  }
}
"""


# ---------------------------------------------------------------------------
# Legacy classification
# ---------------------------------------------------------------------------


class TestLegacyClassification:
    def test_all_is_full_scan_even_with_a_candidate_key(self):
        plan = _plan(LEGACY_ALL)
        (table,) = plan.tables
        assert table.analyze_index_usage() is IndexUsage.FULL_SCAN
        assert plan.analyze_index_usage() is IndexUsage.FULL_SCAN

    def test_using_index_is_covering(self):
        table = _plan(LEGACY_COVERING).tables[0]
        assert table.using_index is True
        assert table.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_narrow_used_columns_do_not_imply_coverage(self):
        """A ``used_columns`` subset is not a coverage proof: InnoDB appends the PK."""
        table = _plan(LEGACY_NARROW_COLUMNS_LOOKUP).tables[0]
        assert table.used_columns == ["status"]
        assert table.using_index is None
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_using_index_for_group_by_is_covering(self):
        table = _plan(LEGACY_GROUP_BY_COVERING).tables[0]
        assert table.using_index_for_group_by is True
        assert table.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_index_condition_pushdown_is_lookup(self):
        table = _plan(LEGACY_ICP_LOOKUP).tables[0]
        assert table.using_index_condition is True
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_skip_scan_is_lookup(self):
        table = _plan(LEGACY_SKIP_SCAN_LOOKUP).tables[0]
        assert table.using_index_for_skip_scan is True
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_index_merge_with_array_key_is_lookup(self):
        table = _plan(LEGACY_INDEX_MERGE_LOOKUP).tables[0]
        assert table.key == ["idx_status", "idx_amount"]
        assert table.key_names() == ["idx_status", "idx_amount"]
        assert table.is_primary_key() is False
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_index_merge_with_using_index_is_covering(self):
        table = _plan(LEGACY_INDEX_MERGE_COVERING).tables[0]
        assert table.key == ["idx_status", "idx_amount"]
        assert table.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_index_primary_is_covering_without_using_index(self):
        table = _plan(LEGACY_INDEX_PRIMARY).tables[0]
        assert table.key_names() == ["PRIMARY"]
        assert table.is_primary_key() is True
        assert table.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_index_primary_with_using_index_false_is_lookup(self):
        table = _plan(LEGACY_INDEX_PRIMARY_NOT_USING_INDEX).tables[0]
        assert table.using_index is False
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_index_other_key_is_lookup(self):
        table = _plan(LEGACY_INDEX_OTHER_KEY).tables[0]
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_const_with_a_key_is_lookup(self):
        table = _plan(LEGACY_CONST_LOOKUP).tables[0]
        assert table.access_type == "const"
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_blank_access_type_is_unknown(self):
        """A node without an access type is never collected; the helper says unknown."""
        plan = MySQLExplainJsonPlan.from_text(LEGACY_CONST_LOOKUP)
        assert plan.schema == "legacy"
        table = plan.tables[0]
        untyped = table.model_copy(update={"access_type": "  "})
        assert untyped.analyze_index_usage() is IndexUsage.UNKNOWN

    def test_filesort_and_temp_flags_do_not_change_coverage(self):
        table = _plan(LEGACY_MESSAGE_AND_COVERING).tables[0]
        assert table.message == "Using where"
        assert table.analyze_index_usage() is IndexUsage.COVERING_INDEX


# ---------------------------------------------------------------------------
# Legacy traversal
# ---------------------------------------------------------------------------


class TestLegacyTraversal:
    def test_select_id_is_propagated(self):
        plan = _plan(LEGACY_ALL)
        assert plan.tables[0].select_id == 1

    def test_subquery_tables_carry_their_own_select_id(self):
        plan = _plan(LEGACY_SELECT_LIST_SUBQUERY)
        assert [t.table_name for t in plan.tables] == ["orders", "items"]
        assert [t.select_id for t in plan.tables] == [1, 2]

    @pytest.mark.parametrize(
        "fixture",
        [LEGACY_ORDERING_OPERATION, LEGACY_GROUPING_OPERATION, LEGACY_DUPLICATES_REMOVAL],
    )
    def test_wrappers_are_descended_into_and_flags_are_ignored(self, fixture):
        plan = _plan(fixture)
        assert len(plan.tables) == 1
        assert plan.tables[0].using_filesort is None
        assert plan.tables[0].using_temporary_table is None
        assert plan.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_union_result_pseudo_node_is_not_collected(self):
        plan = _plan(LEGACY_UNION_RESULT)
        assert [t.table_name for t in plan.tables] == ["orders", "items"]
        assert plan.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_materialized_subquery_is_traversed_instead_of_the_pseudo_node(self):
        plan = _plan(LEGACY_MATERIALIZED)
        assert len(plan.tables) == 1
        assert plan.tables[0].table_name == "items"
        assert plan.tables[0].select_id == 2
        assert plan.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_message_only_plan_has_no_tables(self):
        plan = _plan(LEGACY_MESSAGE_ONLY)
        assert plan.supported is True
        assert plan.tables == []
        assert plan.analyze_index_usage() is IndexUsage.UNKNOWN

    def test_unknown_access_type_without_a_key_is_full_scan(self):
        """The legacy family has no unknown bucket: rule 10 settles a non-blank type."""
        plan = _plan(LEGACY_UNKNOWN_ACCESS_TYPE)
        assert len(plan.tables) == 1
        assert plan.analyze_index_usage() is IndexUsage.FULL_SCAN


class TestLegacyPlanAggregation:
    def test_covering_plus_full_scan_is_full_scan(self):
        assert _verdict(LEGACY_JOIN_COVERING_AND_ALL) is IndexUsage.FULL_SCAN

    def test_covering_plus_lookup_is_lookup(self):
        assert _verdict(LEGACY_JOIN_COVERING_AND_LOOKUP) is IndexUsage.INDEX_WITH_LOOKUP

    def test_all_covering_is_covering(self):
        assert _verdict(LEGACY_JOIN_ALL_COVERING) is IndexUsage.COVERING_INDEX
        assert _verdict(LEGACY_SELECT_LIST_SUBQUERY) is IndexUsage.COVERING_INDEX
        assert _verdict(LEGACY_UNION_RESULT) is IndexUsage.COVERING_INDEX


# ---------------------------------------------------------------------------
# Modern classification and traversal
# ---------------------------------------------------------------------------


class TestModernClassification:
    def test_covering_flag_is_trusted(self):
        plan = _plan(MODERN_COVERING)
        (table,) = plan.tables
        assert plan.schema == "modern"
        assert plan.schema_version == "2.1"
        assert table.covering is True
        assert table.index_name == "idx_orders_status"
        assert table.key_names() == ["idx_orders_status"]
        assert plan.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_covering_false_is_lookup(self):
        table = _plan(MODERN_LOOKUP).tables[0]
        assert table.covering is False
        # A narrow key_columns list is not a coverage proof either.
        assert table.key_columns == ["status"]
        assert table.analyze_index_usage() is IndexUsage.INDEX_WITH_LOOKUP

    def test_index_merge_without_a_covering_flag_is_unknown(self):
        table = _plan(MODERN_INDEX_MERGE_NO_FLAG).tables[0]
        assert table.covering is None
        assert table.analyze_index_usage() is IndexUsage.UNKNOWN

    def test_table_access_is_full_scan(self):
        plan = _plan(MODERN_TABLE_SCAN)
        assert plan.tables[0].analyze_index_usage() is IndexUsage.FULL_SCAN
        assert plan.analyze_index_usage() is IndexUsage.FULL_SCAN

    def test_unrecognised_access_type_is_unknown(self):
        plan = _plan(MODERN_UNKNOWN_ACCESS)
        assert len(plan.tables) == 1
        assert plan.tables[0].access_type == "spatial_scan"
        assert plan.tables[0].analyze_index_usage() is IndexUsage.UNKNOWN
        assert plan.analyze_index_usage() is IndexUsage.UNKNOWN

    def test_numeric_schema_version_is_normalised(self):
        plan = _plan(MODERN_NUMERIC_VERSION)
        assert plan.schema_version == "2.1"
        assert plan.schema == "modern"


class TestModernTraversal:
    def test_temporary_wrapper_is_skipped_but_its_inputs_are_read(self):
        plan = _plan(MODERN_TEMPORARY_WRAPPER)
        assert [t.table_name for t in plan.tables] == ["orders"]
        assert plan.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_join_wrapper_is_not_a_table_and_inputs_are_read(self):
        plan = _plan(MODERN_JOIN_INPUTS)
        assert [t.table_name for t in plan.tables] == ["orders", "items"]
        assert plan.tables[0].access_type == "table"
        assert plan.analyze_index_usage() is IndexUsage.FULL_SCAN

    def test_select_one_reads_no_table(self):
        plan = _plan(MODERN_SELECT_ONE)
        assert plan.supported is True
        assert plan.tables == []
        assert plan.analyze_index_usage() is IndexUsage.UNKNOWN


# ---------------------------------------------------------------------------
# Schema dispatch and malformed documents
# ---------------------------------------------------------------------------


class TestSchemaDispatch:
    def test_unknown_version_is_unsupported_and_never_guessed(self):
        plan = _plan(MODERN_VERSION_THREE)
        assert plan.schema == "unsupported"
        assert plan.supported is False
        assert plan.schema_version == "3.0"
        assert plan.tables == []
        assert plan.analyze_index_usage() is IndexUsage.UNKNOWN

    def test_invalid_json_raises_the_dialect_error(self):
        with pytest.raises(DatabaseError) as caught:
            _result('{"query_block": {"select_id": 1, ')
        assert isinstance(caught.value.__cause__, ValueError)

    def test_non_object_root_raises_the_dialect_error(self):
        with pytest.raises(DatabaseError) as caught:
            MySQLExplainJsonPlan.from_text('[{"query_block": {"select_id": 1}}]')
        assert "root" in str(caught.value)

    def test_array_shaped_plan_cell_is_not_json_shaped(self):
        """Only an object is a plan; an array cell is reported as a wrong answer."""
        with pytest.raises(DatabaseError) as caught:
            _result('[{"query_block": {"select_id": 1}}]')
        assert "JSON object" in str(caught.value)

    def test_scalar_root_raises_the_dialect_error(self):
        with pytest.raises(DatabaseError):
            _result("42")

    def test_document_without_any_schema_marker_raises(self):
        with pytest.raises(DatabaseError) as caught:
            MySQLExplainJsonPlan.from_document({"something": 1})
        assert "unrecognised" in str(caught.value)


# ---------------------------------------------------------------------------
# Result-shape detection
# ---------------------------------------------------------------------------


class TestResultShapeDetection:
    def test_json_answer_is_detected_from_the_single_cell(self):
        result = _result(LEGACY_COVERING)
        assert result.plan_format == "json"
        assert result.json_plan is not None
        assert result.rows == []
        assert result.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_tree_answer_is_text_only(self):
        tree_text = (
            "-> Table scan on orders  (cost=0.55 rows=4)\n"
            "    -> Filter: (orders.status = 'pending')\n"
        )
        result = MySQLExplainResult.from_raw_rows([{"EXPLAIN": tree_text}], _SQL_TREE, 0.0)
        assert result.plan_format == "tree"
        assert result.rows == []
        assert result.json_plan is None
        assert result.analyze_index_usage() is IndexUsage.UNKNOWN

    def test_lower_case_analyze_column_is_accepted(self):
        result = MySQLExplainResult.from_raw_rows(
            [{"analyze": "-> Table scan on orders  (cost=0.55 rows=4)"}], _SQL_TREE, 0.0
        )
        assert result.plan_format == "tree"

    def test_tabular_answer_keeps_the_twelve_column_rows(self):
        tabular_row = {
            "id": 1,
            "select_type": "SIMPLE",
            "table": "orders",
            "partitions": None,
            "type": "ALL",
            "possible_keys": None,
            "key": None,
            "key_len": None,
            "ref": None,
            "rows": 4,
            "filtered": 100.0,
            "Extra": "Using where",
        }
        result = MySQLExplainResult.from_raw_rows([tabular_row], _SQL_TABULAR, 0.0)
        assert result.plan_format == "tabular"
        assert result.json_plan is None
        assert len(result.rows) == 1
        assert result.rows[0].extra == "Using where"
        assert result.analyze_index_usage() is IndexUsage.FULL_SCAN

    def test_json_request_answered_with_tree_text_raises(self):
        with pytest.raises(DatabaseError) as caught:
            MySQLExplainResult.from_raw_rows(
                [{"EXPLAIN": "-> Table scan on orders  (cost=0.55 rows=4)"}],
                "EXPLAIN FORMAT=JSON SELECT * FROM orders",
                0.0,
            )
        assert "FORMAT=JSON" in str(caught.value)

    def test_json_plan_wins_over_tabular_rows(self):
        result = MySQLExplainResult.from_raw_rows(
            [{"EXPLAIN": MODERN_COVERING}], _SQL_JSON, 0.0
        )
        both = result.model_copy(
            update={"rows": [MySQLExplainRow(type="ALL", key=None)]}
        )
        assert both.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_tabular_rows_are_used_when_no_plan_is_present(self):
        result = MySQLExplainResult(
            raw_rows=[],
            sql=_SQL_TABULAR,
            duration=0.0,
            rows=[MySQLExplainRow(type="ref", key="idx_cov", extra="Using index")],
        )
        assert result.plan_format == "tabular"
        assert result.analyze_index_usage() is IndexUsage.COVERING_INDEX


# ---------------------------------------------------------------------------
# Robustness against future properties
# ---------------------------------------------------------------------------


class TestFutureProperties:
    def test_unknown_properties_are_preserved_and_ignored(self):
        plan = _plan(LEGACY_FUTURE_PROPERTY)
        assert plan.model_extra["brand_new_root_property"] == {"hint": "ignore me"}
        assert plan.raw_plan["brand_new_root_property"] == {"hint": "ignore me"}
        assert plan.tables[0].model_extra["brand_new_property"] == {"nested": [1, 2]}
        assert plan.analyze_index_usage() is IndexUsage.COVERING_INDEX

    def test_cost_info_is_typed_and_keeps_unknown_cost_properties(self):
        plan = _plan(MODERN_COVERING)
        table = plan.tables[0]
        assert table.cost_info is not None
        assert table.cost_info.prefix_cost == "0.30"
        assert table.estimated_total_cost == 0.25

    def test_legacy_cost_strings_are_kept_as_reported(self):
        table = _plan(LEGACY_ALL).tables[0]
        assert table.cost_info is not None
        assert table.cost_info.prefix_cost == "0.95"
        assert table.cost_info.data_read_per_join == "64"


# ---------------------------------------------------------------------------
# Readers used directly
# ---------------------------------------------------------------------------


class TestReaderClasses:
    def test_legacy_reader_reads_its_own_document(self):
        document = json.loads(LEGACY_ALL)
        plan = MySQLExplainJsonLegacyPlanReader(document).read()
        assert plan.schema == "legacy"
        assert plan.supported is True
        assert plan.raw_plan == document

    def test_modern_reader_reads_its_own_document(self):
        document = json.loads(MODERN_COVERING)
        plan = MySQLExplainJsonModernPlanReader(document).read()
        assert plan.schema == "modern"
        assert plan.schema_version == "2.1"

    def test_plan_text_entry_point_matches_document_entry_point(self):
        text_plan = MySQLExplainJsonPlan.from_text(MODERN_COVERING)
        document_plan = MySQLExplainJsonPlan.from_document(json.loads(MODERN_COVERING))
        assert text_plan.analyze_index_usage() is document_plan.analyze_index_usage()
