from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass(frozen=True)
class Settings:
    database_url: str = "shelfwise.db"
    api_key: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("SHELFWISE_DB", "shelfwise.db"),
            api_key=os.getenv("SHELFWISE_API_KEY"),
        )

    @property
    def db_path(self) -> Path:
        return Path(self.database_url)
