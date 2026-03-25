from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CHAINTRACE_", case_sensitive=False)

    secret_key: str = "change-me-in-production"
    demo_mode: bool = True

    project_root: Path = Path(__file__).resolve().parents[1]
    instance_dir: Path = project_root / "instance"
    uploads_dir: Path = project_root / "uploads"

    database_url: Optional[str] = None

    @property
    def sqlite_path(self) -> Path:
        return self.instance_dir / "chaintrace.db"

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite+pysqlite:///{self.sqlite_path.as_posix()}"


settings = Settings()
