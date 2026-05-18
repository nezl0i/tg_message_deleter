from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from datetime import date

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    tg_api_id: int = Field(alias="TG_API_ID")
    tg_api_hash: str = Field(alias="TG_API_HASH")
    tg_session_name: str = Field(default="session", alias="TG_SESSION_NAME")
    tg_timezone_offset: int = Field(default=3, alias="TG_TIMEZONE_OFFSET")
    tg_topic_id: int = Field(alias="TG_TOPIC_ID")
    tg_chat_id: int = Field(alias="TG_CHAT_ID")
    tg_start_date: date = Field(alias="TG_START_DATE")
    tg_end_date: date = Field(alias="TG_END_DATE")
    tg_dry_run: bool = Field(default=True, alias="TG_DRY_RUN")