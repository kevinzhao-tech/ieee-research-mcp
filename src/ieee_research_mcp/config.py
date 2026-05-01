"""Environment-based configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Config:
    ieee_api_key: str | None
    contact_email: str
    user_agent: str

    @classmethod
    def from_env(cls) -> "Config":
        contact = os.getenv("CONTACT_EMAIL", "anonymous@example.com")
        return cls(
            ieee_api_key=os.getenv("IEEE_XPLORE_API_KEY") or None,
            contact_email=contact,
            user_agent=(
                f"ieee-research-mcp/0.1 "
                f"(+https://github.com/kevinzhao-tech/ieee-research-mcp; "
                f"mailto:{contact})"
            ),
        )


CONFIG = Config.from_env()
