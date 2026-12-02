# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/cli/test_cli_rich_smoke.py
"""The with-rich smoke set: a table or panel reached the console, and that is all.

``rich`` is optional. With it installed the default format renders a table or a
panel; without it the same command emits JSON. The two states divide the coverage
rather than repeat it -- every content assertion lives on the no-rich side, in the
modules marked ``pytestmark = no_rich``.

So these tests deliberately say nothing about *what* the command reports. A
console lays a table out to its own width and truncates wide cells, which makes
"the cell says this" an unstable assertion; and a reader of a table is not
reading text. What the claim reduces to is: the rich path was taken and a
renderable reached the console. One test per notable command, so the path is
exercised somewhere without turning the rich run into a second copy of the
content suite.

The handlers are driven with a stub backend and the provider the command builds
for ``"table"``, so no server is involved: this module runs in the connection-free
CI job that installs rich.
"""

import argparse
from types import SimpleNamespace

from rhosocial.activerecord.backend.impl.mysql.__main__ import main
from rhosocial.activerecord.backend.impl.mysql.cli import introspect as introspect_mod
from rhosocial.activerecord.backend.impl.mysql.cli import status as status_mod
from rhosocial.activerecord.backend.impl.mysql.cli.output import create_provider
from rhosocial.activerecord.backend.introspection.status import (
    ServerOverview,
    StatusCategory,
    StatusItem,
)
from support.rich_env import requires_rich

pytestmark = requires_rich

#: A rich render leaves either styling (a forced terminal carries SGR escapes)
#: or a drawn frame (box-drawing characters). Either one proves the path ran;
#: nothing here inspects the words or values inside the frame.
_STYLE_MARKS = (
    "\x1b[",
    "\u2500",  # horizontal rule
    "\u2502",  # vertical rule
    "\u250c",  # top-left corner
    "\u2510",  # top-right corner
    "\u2514",  # bottom-left corner
    "\u2518",  # bottom-right corner
    "\u251c",  # left tee
    "\u2524",  # right tee
)


def _assert_rendered(text: str) -> None:
    assert any(mark in text for mark in _STYLE_MARKS), text


class _StubBackend:
    """Only the lifecycle the handlers use; the connection object just truthy."""

    def __init__(self, introspector=None):
        self.introspector = introspector
        self._connection = object()

    def connect(self):
        pass

    def introspect_and_adapt(self):
        pass

    def disconnect(self):
        pass


class _StatusIntrospector:
    """A ``status all`` overview with one row, so a table has a body to draw."""

    def get_overview(self):
        return ServerOverview(
            server_version="8.0.35",
            server_vendor="MySQL",
            configuration=[StatusItem("max_connections", 151, StatusCategory.CONFIGURATION)],
        )


def _introspect_args(**overrides) -> argparse.Namespace:
    values = dict(
        type="tables",
        name=None,
        include_system=False,
        is_async=False,
        output="table",
        rich_ascii=False,
    )
    values.update(overrides)
    return argparse.Namespace(**values)


def test_info_renders_styled_text(capsys):
    """``info`` puts a styled report on the console, not the JSON fallback."""
    main(["info", "-o", "table", "--version", "8.0.0"])
    _assert_rendered(capsys.readouterr().out)


def test_query_renders_a_table(capsys):
    """``query`` hands its rows to the rich provider, which draws a table."""
    create_provider("table").display_results([{"n": 1}], title="Query")
    _assert_rendered(capsys.readouterr().out)


def test_status_renders_styled_text(capsys):
    """``status`` puts a styled report on the console, not the JSON fallback."""
    backend = _StubBackend(SimpleNamespace(status=_StatusIntrospector()))
    args = argparse.Namespace(type="all", output="table", verbose=0, is_async=False)
    status_mod._handle_status_sync(args, backend, create_provider("table"))
    _assert_rendered(capsys.readouterr().out)


def test_introspect_renders_a_table(capsys):
    """``introspect`` draws the catalogue rows as a bordered table."""
    introspector = SimpleNamespace(
        list_tables=lambda schema=None, include_system=False: [
            {"name": "orders", "engine": "InnoDB"},
            {"name": "customers", "engine": "InnoDB"},
        ]
    )
    args = _introspect_args()
    introspect_mod._handle_introspect_sync(
        args, _StubBackend(introspector), create_provider("table")
    )
    _assert_rendered(capsys.readouterr().out)
