"""The check of an address and a token (docs/connecting.md#step-by-step)."""

from aiohttp import ClientSession

from .api import NotHomeAloneApi
from .live_events import check_live_events
from .models import ThisConnection


async def check_connection(session: ClientSession, address: str, token: str) -> ThisConnection:
    """Try everything the integration needs, and tell whose token it is."""
    api = NotHomeAloneApi(session, address, token)
    # First, so that the token never goes to something that isn't a NotHomeAlone server.
    await api.meta()
    connection = await api.this_connection()
    await check_live_events(api)
    return connection
