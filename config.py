"""Chargement de la configuration depuis les variables d'environnement."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    discord_token: str
    add_channel_id: int
    scan_channel_id: int
    database_path: str
    off_user_agent: str


def load_settings() -> Settings:
    """Lit la configuration. Lève KeyError si une variable obligatoire manque."""
    return Settings(
        discord_token=os.environ["DISCORD_TOKEN"],
        add_channel_id=int(os.environ["DISCORD_CHANNEL_ADD_ID"]),
        scan_channel_id=int(os.environ["DISCORD_CHANNEL_SCAN_ID"]),
        database_path=os.getenv("DATABASE_PATH", "products.db"),
        off_user_agent=os.getenv("OFF_USER_AGENT", "YucaMaison/0.1"),
    )
