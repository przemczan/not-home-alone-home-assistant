"""The code that talks to the server stands on its own (docs/decisions/0001)."""

import ast
from pathlib import Path

import pytest

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "nothomealone"
SERVER_FILES = sorted((INTEGRATION / "server").rglob("*.py"))


def outside_imports(source: str) -> set[str]:
    """Name what a file directly in `server/` imports from Home Assistant or the integration."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add("." * node.level + (node.module or ""))
    return {
        name
        for name in found
        if name.startswith("..") or name.split(".")[0] in ("homeassistant", "custom_components")
    }


def test_there_are_server_files() -> None:
    """Without any, the test below would check nothing."""
    assert SERVER_FILES


@pytest.mark.parametrize("path", SERVER_FILES, ids=lambda path: path.name)
def test_imports_nothing_from_home_assistant(path: Path) -> None:
    """No file of `server/` reaches Home Assistant, not through the integration either."""
    assert outside_imports(path.read_text()) == set()


@pytest.mark.parametrize(
    "source",
    [
        "import homeassistant.core",
        "from homeassistant import const",
        "def later():\n    from homeassistant.util import dt",
        "from ..const import DOMAIN",
        "from custom_components.nothomealone import const",
    ],
)
def test_notices_an_import(source: str) -> None:
    """The check itself works."""
    assert outside_imports(source)
