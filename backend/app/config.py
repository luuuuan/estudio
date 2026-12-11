from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str = "sqlite:///./estudio8bit.db"
    cors_origins: str = "http://localhost:4200,https://estudio-5ite.onrender.com"
    supabase_url: str = "https://dvaerkinjahtlyteyuki.supabase.co"
    ai_provider: str = "mock"
    ai_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_fallback_model: str = "gemini-3.5-flash-lite"
    gemini_image_model: str = "gemini-3.1-flash-lite-image"
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = "project-assets"
    image_generation_enabled: bool = False
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_image_model: str = "@cf/black-forest-labs/flux-2-klein-4b"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
