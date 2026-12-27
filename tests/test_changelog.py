"""The release takes its text from the changelog (docs/checks-and-releases.md#making-a-release)."""

import json
from pathlib import Path

REPOSITORY = Path(__file__).parent.parent


def test_has_a_part_for_the_version() -> None:
    """Without one, no release could be made."""
    manifest = REPOSITORY / "custom_components" / "nothomealone" / "manifest.json"
    version = json.loads(manifest.read_text())["version"]

    assert f"## {version}" in (REPOSITORY / "CHANGELOG.md").read_text().splitlines()
