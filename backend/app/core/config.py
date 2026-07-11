from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_user: str = "easytalk"
    postgres_password: str = "changeme"
    postgres_db: str = "easytalk"
    postgres_host: str = "postgres"
    postgres_port: int = 5432

    jwt_secret: str = "changeme"
    jwt_expire_minutes: int = 1440

    encryption_key: str = "changeme"

    llm_proxy_url: str = "http://llm-proxy:8000"
    stt_url: str = "http://stt:8000"
    tts_url: str = "http://tts:8000"

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
