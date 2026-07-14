from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AI Novel Creation Agent"
    service_name: str = "novel-agent-backend"
    api_version: str = "v1"
    host: str = Field(
        default="127.0.0.1",
        validation_alias=AliasChoices("NOVEL_AGENT_HOST", "NOVAL_AGENT_HOST"),
    )
    port: int = Field(
        default=8765,
        validation_alias=AliasChoices("NOVEL_AGENT_PORT", "NOVAL_AGENT_PORT"),
    )
    auth_token: str = Field(
        default="",
        validation_alias=AliasChoices("NOVEL_AGENT_AUTH_TOKEN", "NOVAL_AGENT_AUTH_TOKEN"),
    )
    instance_id: str = Field(
        default="standalone-dev",
        validation_alias=AliasChoices("NOVEL_AGENT_INSTANCE_ID", "NOVAL_AGENT_INSTANCE_ID"),
    )
    data_dir: Path = Field(
        default=Path("data"),
        validation_alias=AliasChoices("NOVEL_AGENT_DATA_DIR", "NOVAL_AGENT_DATA_DIR"),
    )
    log_dir: Path = Field(
        default=Path("logs"),
        validation_alias=AliasChoices("NOVEL_AGENT_LOG_DIR", "NOVAL_AGENT_LOG_DIR"),
    )
    renderer_origin: str = Field(
        default="http://127.0.0.1:5173",
        validation_alias=AliasChoices("NOVEL_AGENT_RENDERER_ORIGIN", "NOVAL_AGENT_RENDERER_ORIGIN"),
    )

    model_config = SettingsConfigDict(populate_by_name=True, extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
