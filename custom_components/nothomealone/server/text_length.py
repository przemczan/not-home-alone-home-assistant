"""How long a text is for the server."""


def length_for_server(text: str) -> int:
    """Count as JavaScript does, where an emoji counts as two or more."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2
