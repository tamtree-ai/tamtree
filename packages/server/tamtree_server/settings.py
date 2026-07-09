"""§18.1 settings — the only module that reads the environment."""

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str = Field(
        default="postgresql+asyncpg://tamtree:tamtree@localhost:5432/tamtree",
        validation_alias=AliasChoices("TAMTREE_DATABASE_URL", "DATABASE_URL"),
    )
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        validation_alias=AliasChoices("TAMTREE_REDIS_URL", "REDIS_URL"),
    )
    object_store_url: str = Field(
        default="file://.tamtree/objects",  # single-node dev backend (A1, §18.1)
        validation_alias=AliasChoices("TAMTREE_OBJECT_STORE", "OBJECT_STORE"),
    )
    # Optional external Qdrant vector store (P6.3). Unset ⇒ the qdrant adapter
    # stays unregistered and KBs use the built-in pgvector default.
    qdrant_url: str = Field(default="", validation_alias="TAMTREE_QDRANT_URL")
    qdrant_api_key: str = Field(default="", validation_alias="TAMTREE_QDRANT_API_KEY")
    env: str = Field(default="dev", validation_alias="TAMTREE_ENV")
    log_level: str = Field(default="info", validation_alias="TAMTREE_LOG_LEVEL")
    jwt_secret: str = Field(default="", validation_alias="TAMTREE_JWT_SECRET")
    root_key: str = Field(default="", validation_alias="TAMTREE_ROOT_KEY")
    # SEC-B2 root rotation: during a `tamtree keys rotate-root` the operator
    # sets the previous root key here so DEKs still wrapped under it stay
    # decryptable until they are re-wrapped.
    root_key_previous: str = Field(default="", validation_alias="TAMTREE_ROOT_KEY_PREVIOUS")
    public_url: str = Field(default="http://localhost:5173", validation_alias="TAMTREE_PUBLIC_URL")
    temporal_address: str = Field(
        default="localhost:7233", validation_alias="TAMTREE_TEMPORAL_ADDRESS"
    )
    temporal_namespace_runs: str = Field(
        default="tamtree-runs", validation_alias="TAMTREE_TEMPORAL_NAMESPACE_RUNS"
    )
    temporal_namespace_system: str = Field(
        default="tamtree-system", validation_alias="TAMTREE_TEMPORAL_NAMESPACE_SYSTEM"
    )
    ws_max_concurrent_heavy: int = Field(
        default=4, validation_alias="TAMTREE_WS_MAX_CONCURRENT_HEAVY"
    )
    egress_block_private: bool | None = Field(
        default=None, validation_alias="TAMTREE_EGRESS_BLOCK_PRIVATE"
    )

    def egress_block_private_effective(self) -> bool:
        """SEC-C1 default: block private ranges in prod, allow in dev/Compose."""
        if self.egress_block_private is not None:
            return self.egress_block_private
        return self.env == "prod"
