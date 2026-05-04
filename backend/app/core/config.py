from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application
    app_env: str = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"
    secret_key: str = "change-me-in-production"
    cors_origins: str = ""  # comma-separated allowed origins (e.g. "https://reclaim.up.railway.app")

    # JWT
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480

    # Database
    database_url: str = "postgresql+asyncpg://reclaim:reclaim_pass@localhost:5432/reclaim_db"
    database_url_sync: str = "postgresql+psycopg2://reclaim:reclaim_pass@localhost:5432/reclaim_db"

    @property
    def async_database_url(self) -> str:
        """Ensure the URL uses the asyncpg driver."""
        url = self.database_url
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def sync_database_url(self) -> str:
        """Ensure the URL uses the psycopg2 driver."""
        url = self.database_url_sync or self.database_url
        for prefix in ("postgresql+asyncpg://", "postgresql://"):
            if url.startswith(prefix):
                url = url.replace(prefix, "postgresql+psycopg2://", 1)
                break
        return url

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # LLM provider toggle
    # When False (default): use standard OpenAI API via OPENAI_API_KEY (dev / pre-Azure)
    # When True: use Azure OpenAI deployments (production / data residency)
    use_azure_openai: bool = False

    # Standard OpenAI (default for dev/demo)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_base_url: str = ""  # optional override (e.g. for proxies)

    # Azure OpenAI (UAE North — production)
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-08-01-preview"
    azure_openai_gpt4o_deployment: str = "gpt-4o"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"

    # Azure Blob Storage (UAE North)
    azure_storage_connection_string: str = ""
    azure_storage_container_phi: str = "reclaim-phi-documents"
    azure_storage_account_name: str = ""

    # Azure Key Vault
    azure_key_vault_url: str = ""

    # Shafafiya
    shafafiya_base_url: str = "https://shafafiyapte.doh.gov.ae/v3/webservices.asmx"
    shafafiya_wsdl_url: str = "https://shafafiyapte.doh.gov.ae/v3/webservices.asmx?WSDL"
    shafafiya_login: str = ""
    shafafiya_password: str = ""
    shafafiya_sender_id: str = ""
    shafafiya_receiver_id: str = ""
    shafafiya_poll_interval_auth: int = 120
    shafafiya_poll_interval_prescription: int = 30

    # Clinical criteria
    criteria_embedding_batch_size: int = 50
    criteria_rag_top_k: int = 5

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"


@lru_cache
def get_settings() -> Settings:
    return Settings()
