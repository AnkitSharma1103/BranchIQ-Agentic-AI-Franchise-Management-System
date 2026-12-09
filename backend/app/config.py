from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./franchiseai_dev.db"
    jwt_secret: str = "dev-only-change-me"
    jwt_expire_minutes: int = 480
    cors_origins: str = "http://localhost:5173"
    # Google Gemini (online AI). Leave GEMINI_API_KEY empty to run fully offline. The key stays on the server only.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout: float = 15.0
    ai_mode: str = "hybrid"  # hybrid = Gemini answers when available with an offline fallback; offline = never call Gemini
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_from_name: str = "FranchiseAI"
    smtp_starttls: bool = True
    smtp_ssl: bool = False


settings = Settings()
