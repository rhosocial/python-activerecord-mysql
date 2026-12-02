# tests/support/cli_marks.py
"""The two sides every CLI output test has to pick.

``rich`` is optional: with it the ``table`` format renders a styled table, and
without it the same command falls back to JSON.  A test can only judge one of
those outcomes, so it says which one:

* ``no_rich`` -- the test asserts what the bytes say (JSON/CSV/TSV text, field
  values, column text).  That is the no-rich deliverable, so it is skipped when
  rich is installed and the table would replace the text.
* ``requires_rich`` -- the test asserts only that a rich render happened (a
  table reached the console, styled output carries ANSI).  It is style-only and
  skipped when the module is absent.

``RICH_AVAILABLE`` is the CLI's own flag, read from the same module the command
reads it from, so the markers cannot disagree with the code under test.
"""

import pytest

from rhosocial.activerecord.backend.impl.mysql.cli.output import RICH_AVAILABLE

requires_rich = pytest.mark.skipif(
    not RICH_AVAILABLE,
    reason="rich is not installed, so the rich provider does not exist",
)

no_rich = pytest.mark.skipif(
    RICH_AVAILABLE,
    reason="rich renders a table here; the content is asserted in the no-rich run",
)
