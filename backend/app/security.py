from dataclasses import dataclass

import httpx
from fastapi import Depends, Header, HTTPException, status
from jose import jwt
from jose.exceptions import JWTError

from app.config import Settings, get_settings


@dataclass
class CurrentUser:
    sub: str
    username: str
    roles: list[str]
    access_token: str | None = None


class KeycloakJWTValidator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._jwks_cache: dict | None = None

    async def _get_jwks(self) -> dict:
        if self._jwks_cache is None:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(self.settings.jwks_url)
                response.raise_for_status()
                self._jwks_cache = response.json()
        return self._jwks_cache

    async def validate(self, token: str) -> CurrentUser:
        jwks = await self._get_jwks()
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        key = next((item for item in jwks.get("keys", []) if item.get("kid") == kid), None)
        if not key:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token signing key not found.")
        try:
            payload = jwt.decode(
                token,
                key,
                algorithms=[key.get("alg", "RS256")],
                issuer=self.settings.issuer,
                options={"verify_aud": False},
            )
        except JWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid JWT token.") from exc
        self._validate_audience(payload)
        realm_access = payload.get("realm_access", {})
        resource_access = payload.get("resource_access", {})
        client_roles: list[str] = []
        for client_data in resource_access.values():
            if isinstance(client_data, dict):
                client_roles.extend(client_data.get("roles", []))
        return CurrentUser(
            sub=payload.get("sub", "anonymous"),
            username=payload.get("preferred_username", "anonymous"),
            roles=sorted(set(realm_access.get("roles", []) + client_roles)),
            access_token=token,
        )

    def _validate_audience(self, payload: dict) -> None:
        expected = set(self.settings.expected_audiences)
        token_aud = payload.get("aud", [])
        if isinstance(token_aud, str):
            token_audiences = {token_aud}
        else:
            token_audiences = set(token_aud)
        azp = payload.get("azp")
        if azp:
            token_audiences.add(azp)
        if expected and token_audiences.isdisjoint(expected):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unexpected token audience.")


async def get_current_user(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if not settings.enable_auth:
        return CurrentUser(sub="local-dev", username="dev-user", roles=["lab_admin"], access_token=None)
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    token = authorization.replace("Bearer ", "", 1)
    validator = KeycloakJWTValidator(settings)
    return await validator.validate(token)


def require_roles(*required_roles: str):
    async def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if required_roles and not any(role in user.roles for role in required_roles):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role.")
        return user

    return dependency
