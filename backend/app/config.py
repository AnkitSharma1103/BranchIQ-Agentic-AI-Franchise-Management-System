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
    ai_mode: str = "hybrid"  # hybrid = offline engine + Gemini insight when available; offline = never call Gemini

    # Brevo transactional email (HTTP API)
    brevo_api_key: str = ""
    brevo_from_email: str = ""
    brevo_from_name: str = "BranchIQ"

    # Email OTP security and expiry
    otp_expire_minutes: int = 5
    otp_max_attempts: int = 5
    otp_resend_seconds: int = 60
    otp_secret: str = ""
    otp_token_expire_minutes: int = 15


settings = Settings()
