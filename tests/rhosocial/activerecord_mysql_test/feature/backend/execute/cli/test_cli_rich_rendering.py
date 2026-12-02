# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/cli/test_cli_rich_rendering.py
"""The with-rich side of the CLI output split: rendering happened, and nothing else.

Every other CLI test asks what the bytes say -- JSON values, CSV rows, error
messages -- and those live on the no-rich side (``support.cli_marks.no_rich``),
because without rich the text *is* the deliverable. Here the subject is only
the rendering: when rich is installed the command must use it, and the observable
proof is styled output (ANSI) for the styled reports and a bordered table for
the record listings. Nothing here pins a value, a column name or a sentence:
a human reading a table is not reading text, so the content is not the point.

One test per notable command, which is what keeps this file a smoke set rather
than a second copy of the content suite.
"""

import pytest

from rhosocial.activerecord.backend.impl.mysql.__main__ import main
from support.cli_marks import requires_rich

#: The styled reports (``info``, ``status``) render through a forced-terminal
#: console, so ANSI escapes are what a captured stdout carries when they ran.
ANSI = "\x1b["
#: A rich table draws a horizontal and a vertical rule in box-drawing glyphs.
BOX = {"─", "│"}

pytestmark = requires_rich

PROBE_TABLE = "cli_rich_probe"


def _cli_args(backend, *rest) -> list:
    """CLI arguments that reach the same server as *backend*, asking for a table."""
    config = backend.config
    args = [
        *rest,
        "--host",
        config.host,
        "--port",
        str(config.port),
        "--database",
        config.database,
        "--user",
        config.username,
        "--password",
        config.password or "",
        "--charset",
        config.charset or "utf8mb4",
    ]
    if getattr(config, "ssl_disabled", None):
        args.extend(["--ssl", "disabled"])
    return args + ["-o", "table"]


def _run(capsys, args) -> str:
    """Run the CLI and return what reached stdout."""
    main(args)
    return capsys.readouterr().out


@pytest.fixture
def probed_backend(mysql_backend_single):
    """The live scenario with one table the listing commands can render."""
    backend = mysql_backend_single
    backend.executescript(
        f"DROP TABLE IF EXISTS {PROBE_TABLE}; "
        f"CREATE TABLE {PROBE_TABLE} ("
        "id INT AUTO_INCREMENT PRIMARY KEY, "
        "name VARCHAR(64) NOT NULL"
        ");"
    )
    backend.introspector.clear_cache()
    yield backend
    try:
        backend.introspector.clear_cache()
        backend.executescript(f"DROP TABLE IF EXISTS {PROBE_TABLE};")
    except Exception:
        pass


def test_info_renders_styled_text(capsys):
    """``info`` puts a styled report on the console, not the JSON fallback."""
    assert ANSI in _run(capsys, ["info"])


def test_query_renders_a_table(capsys, mysql_backend_single):
    """``query`` draws the rows as a bordered table."""
    out = _run(capsys, _cli_args(mysql_backend_single, "query", "SELECT 1"))
    assert BOX <= set(out)


def test_status_renders_styled_text(capsys, mysql_backend_single):
    """``status`` puts a styled report on the console, not the JSON fallback."""
    assert ANSI in _run(capsys, _cli_args(mysql_backend_single, "status", "all"))


def test_introspect_renders_a_table(capsys, probed_backend):
    """``introspect`` draws the catalogue rows as a bordered table."""
    out = _run(capsys, _cli_args(probed_backend, "introspect", "tables"))
    assert BOX <= set(out)
