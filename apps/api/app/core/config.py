from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    nta_api_key: str = ""
    gtfs_url: str = "https://www.transportforireland.ie/transitData/Data/GTFS_Realtime.zip"
    nta_trip_updates_url: str = "https://api.nationaltransport.ie/gtfsr/v2/TripUpdates"
    nta_vehicles_url: str = "https://api.nationaltransport.ie/gtfsr/v2/Vehicles"


settings = Settings()