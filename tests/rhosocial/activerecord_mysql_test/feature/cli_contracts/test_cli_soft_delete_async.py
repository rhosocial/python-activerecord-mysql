# tests/rhosocial/activerecord_mysql_test/feature/cli_contracts/test_cli_soft_delete_async.py
"""Bridge to the shared ``feature/cli`` contract."""
from rhosocial.activerecord.testsuite.feature.cli.test_cli_soft_delete_async import *  # noqa: F401,F403

from support.cli_marks import no_rich

#: The shared contract reads the CLI's own output, so its content is judged
#: here; the rich run only smokes the rendering.
pytestmark = no_rich
