from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    nta_api_key: str = ""
    gtfs_url: str = "https://www.transportforireland.ie/transitData/Data/GTFS_Realtime.zip"


settings = Settings()