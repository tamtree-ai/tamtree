"""§18.1 settings — the only module that reads the environment."""

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str = Field(
        default="postgresql+asyncpg://tamtree:tamtree@localhost:5432/tamtree",
        validation_alias=AliasChoices("TAMTREE_DATABASE_URL", "DATABASE_URL"),
    )
    env: str = Field(default="dev", validation_alias="TAMTREE_ENV")
    log_level: str = Field(default="info", validation_alias="TAMTREE_LOG_LEVEL")
