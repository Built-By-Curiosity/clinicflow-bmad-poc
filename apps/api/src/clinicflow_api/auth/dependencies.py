from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from clinicflow_api.auth.models import Role
from clinicflow_api.auth.service import CurrentStaff, InvalidTokenError, read_token
from clinicflow_api.core.clock import ClockDep

_bearer = HTTPBearer(auto_error=False)


def not_logged_in() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Not logged in or session expired",
        headers={"WWW-Authenticate": "Bearer"},
    )


class RoleGuard:
    """Refuses a request without a valid token (401) or an allowed role (403).

    A class, so the route-walk test can recognise it in a route's dependencies.
    """

    def __init__(self, roles: frozenset[Role]) -> None:
        self.roles = roles

    def __call__(
        self,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
        clock: ClockDep,
    ) -> CurrentStaff:
        try:
            if credentials is None:
                raise InvalidTokenError
            staff = read_token(credentials.credentials, clock())
        except InvalidTokenError:
            raise not_logged_in() from None
        if staff.role not in self.roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not allow this")
        return staff


def require_roles(*roles: Role) -> RoleGuard:
    """Use on every router or route except /health and /auth/login (AD-7)."""
    if not roles:
        raise ValueError("require_roles needs at least one role")
    return RoleGuard(frozenset(roles))
