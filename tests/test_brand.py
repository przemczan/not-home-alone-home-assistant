"""Home Assistant shows NotHomeAlone's icon wherever it shows the integration."""

from pathlib import Path

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant.typing import ClientSessionGenerator

BRAND = Path(__file__).parent.parent / "custom_components" / "nothomealone" / "brand"


@pytest.mark.parametrize("place", ["integration", "marketplace"])
@pytest.mark.parametrize(
    ("asked_for", "shown"),
    [
        ("icon.png", "icon.png"),
        ("icon@2x.png", "icon@2x.png"),
        ("dark_icon.png", "dark_icon.png"),
        ("dark_icon@2x.png", "dark_icon@2x.png"),
        ("logo.png", "icon.png"),
        ("dark_logo.png", "dark_icon.png"),
    ],
)
async def test_home_assistant_shows_the_icon(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    place: str,
    asked_for: str,
    shown: str,
) -> None:
    """It is served from the integration itself, never as a placeholder."""
    assert await async_setup_component(hass, "brands", {})
    client = await hass_client()

    answer = await client.get(f"/api/brands/{place}/nothomealone/{asked_for}?placeholder=no")

    assert answer.status == 200
    assert await answer.read() == (BRAND / shown).read_bytes()
