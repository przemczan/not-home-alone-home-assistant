"""What can go wrong when talking to a NotHomeAlone server.

No message here holds the token, an address or anything about the family, as they reach the log.
"""


class ServerError(Exception):
    """Anything that kept the server from giving what it was asked for."""


class AddressNotValidError(ServerError):
    """What was typed can't be read as an address."""


class CannotReachServerError(ServerError):
    """Nothing answered at the address."""


class CertificateNotTrustedError(CannotReachServerError):
    """The address answers with a certificate that isn't trusted."""


class NoNotHomeAloneServerError(ServerError):
    """Something answers at the address, but it isn't a NotHomeAlone server."""


class ServerTooOldError(ServerError):
    """The server doesn't know connections yet."""

    def __init__(self, release: str) -> None:
        """Remember the release the server says it is."""
        super().__init__(f"NotHomeAlone {release} is too old")
        self.release = release


class TokenRefusedError(ServerError):
    """The token is unknown, was replaced or has ended."""


class PermissionMissingError(ServerError):
    """The connection isn't allowed this."""

    def __init__(self, problem: str | None) -> None:
        """Remember the problem's name, such as `module-permission-too-low`."""
        super().__init__(f"The connection isn't allowed this ({problem})")
        self.problem = problem


class ModuleSwitchedOffError(ServerError):
    """The family switched the module off, which `this-connection` doesn't tell."""


class TooManyRequestsError(ServerError):
    """The connection asked too often."""

    def __init__(self, retry_after: float) -> None:
        """Remember how many seconds to wait."""
        super().__init__(f"Too many requests, to be tried again in {retry_after:.0f} s")
        self.retry_after = retry_after


class NotConfirmedError(ServerError):
    """The server didn't say whether it did what it was asked, however often it was asked."""


class LiveEventsBlockedError(ServerError):
    """The API answers, but the live events can't be opened."""


class UnexpectedAnswerError(ServerError):
    """The server answered something else than its contracts say."""

    def __init__(
        self,
        what: str,
        *,
        status: int | None = None,
        problem: str | None = None,
        reasons: tuple[str, ...] = (),
    ) -> None:
        """Remember the status, the problem's name and its reasons, when the answer had them."""
        details = ", ".join(str(detail) for detail in (status, problem) if detail is not None)
        super().__init__(f"{what} ({details})" if details else what)
        self.status = status
        self.problem = problem
        self.reasons = reasons
