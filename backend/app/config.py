from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Laboratorio Clinico API"
    database_url: str = "sqlite:///./laboratorio.db"
    backend_cors_origins: str = "http://localhost:3000"
    storage_dir: Path = Path("/app/storage")
    max_file_size_mb: int = 20
    enable_auth: bool = False
    keycloak_expected_audiences: str = "laboratorio-web"

    keycloak_server_url: str = "http://localhost:8080"
    keycloak_realm: str = "laboratorio"
    keycloak_client_id: str = "laboratorio-web"
    keycloak_client_secret: str = ""
    keycloak_admin_client_id: str = "laboratorio-admin"
    keycloak_admin_client_secret: str = ""

    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-20250514"

    allowed_mime_types: tuple[str, ...] = (
        "application/pdf",
        "image/jpeg",
        "image/jpg",
        "image/png",
    )
    allowed_extensions: tuple[str, ...] = (".pdf", ".jpg", ".jpeg", ".png")

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.backend_cors_origins.split(",") if item.strip()]

    @property
    def expected_audiences(self) -> list[str]:
        return [item.strip() for item in self.keycloak_expected_audiences.split(",") if item.strip()]

    @property
    def jwks_url(self) -> str:
        return f"{self.keycloak_server_url}/realms/{self.keycloak_realm}/protocol/openid-connect/certs"

    @property
    def issuer(self) -> str:
        return f"{self.keycloak_server_url}/realms/{self.keycloak_realm}"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings
