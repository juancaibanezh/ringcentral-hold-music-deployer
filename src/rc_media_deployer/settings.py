from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    rc_server_url: str = "https://platform.ringcentral.com"
    rc_client_id: str = ""
    rc_client_secret: str = ""
    rc_jwt_primary: str = ""
    rc_jwt_failover: str | None = None
    rc_media_home: Path = Path("workspace")
    max_workers: int = 5
    site_cooldown_seconds: int = 10

    @property
    def database_path(self) -> Path:
        return self.rc_media_home / "data" / "rc-media.sqlite3"

    @property
    def inbox(self) -> Path:
        return self.rc_media_home / "to-be-uploaded"

    @property
    def success(self) -> Path:
        return self.rc_media_home / "success"

    @property
    def reports(self) -> Path:
        return self.rc_media_home / "reports"

    def ensure_workspace(self) -> None:
        for path in (self.inbox, self.success, self.reports, self.database_path.parent):
            path.mkdir(parents=True, exist_ok=True)
