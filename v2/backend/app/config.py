from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    secret_key: str
    access_token_minutes: int = 60
    cookie_secure: bool = False  # True in production (HTTPS)


settings = Settings()