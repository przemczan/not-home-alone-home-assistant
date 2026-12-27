"""The address of a server, as someone types it."""

from yarl import URL

from .errors import AddressNotValidError


def tidy_address(typed: str) -> str:
    """Read an address as typed: `https://` unless it says otherwise, with no path or last `/`."""
    text = typed.strip()
    if "://" not in text:
        text = f"https://{text}"
    try:
        url = URL(text)
        host, port = url.host, url.port
    except ValueError as error:
        raise AddressNotValidError("Not an address") from error
    if (
        url.scheme not in ("http", "https")
        or not host
        or port == 0
        or any(character.isspace() for character in host)
        # A name and password would take the place of the token.
        or url.user is not None
        or url.password is not None
    ):
        raise AddressNotValidError("Not an address")
    return str(url.origin())
