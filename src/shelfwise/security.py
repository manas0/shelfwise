from __future__ import annotations

from fastapi import Header, HTTPException, status
from shelfwise.config import Settings


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Require an API key only when SHELFWISE_API_KEY is configured."""
    settings = Settings.from_env()
    if settings.api_key is None:
        return
    if x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
