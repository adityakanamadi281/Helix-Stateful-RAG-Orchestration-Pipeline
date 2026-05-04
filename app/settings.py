import os
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    secret_key: str = "change-me-in-prod"

    database_url: str = "sqlite+aiosqlite:///./helix_srop.db"
    chroma_persist_dir: str = "./chroma_db"

    google_api_key: str = ""
    adk_model: str = "gemini-flash-latest"

    llm_timeout_seconds: int = 30
    tool_timeout_seconds: int = 10


settings = Settings()

# Export to environment for libraries (like ADK/GenAI) that look for it there
if settings.google_api_key:
    os.environ["GOOGLE_API_KEY"] = settings.google_api_key
