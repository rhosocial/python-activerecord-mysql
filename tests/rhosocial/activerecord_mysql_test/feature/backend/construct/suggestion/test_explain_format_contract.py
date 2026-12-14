# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_explain_format_contract.py
"""Run the shared EXPLAIN-format suggestion contract against MySQL's dialects.

MySQL's format words are version-gated, so the contract's default dialect is a
modern server and the C10 matrix contributes one dialect per gate. No database
is needed: the suggestions are dialect-level and the version is the only fact
the gates read.
"""

import pytest
from rhosocial.activerecord.backend.expression.statements import ExplainFormat
from rhosocial.activerecord.testsuite.feature.backend.suggestion.explain_format.test_explain_format_contract import *  # noqa: F401,F403,E501

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


@pytest.fixture
def explain_format_dialect():
    """A modern MySQL dialect, which parses every format word it advertises."""
    return MySQLDialect((8, 4, 0))


@pytest.fixture
def explain_format_version_dialects():
    """``(label, dialect, expected formats)`` at each MySQL version gate."""
    return (
        ("5.6.4", MySQLDialect((5, 6, 4)), (ExplainFormat.TEXT,)),
        ("5.6.5", MySQLDialect((5, 6, 5)), (ExplainFormat.TEXT, ExplainFormat.JSON)),
        (
            "8.0.15",
            MySQLDialect((8, 0, 15)),
            (ExplainFormat.TEXT, ExplainFormat.JSON),
        ),
        (
            "8.0.16",
            MySQLDialect((8, 0, 16)),
            (
                ExplainFormat.TEXT,
                ExplainFormat.JSON,
                ExplainFormat.TREE,
                ExplainFormat.TRADITIONAL,
            ),
        ),
        (
            "9.7.0",
            MySQLDialect((9, 7, 0)),
            (
                ExplainFormat.TEXT,
                ExplainFormat.JSON,
                ExplainFormat.TREE,
                ExplainFormat.TRADITIONAL,
            ),
        ),
    )
