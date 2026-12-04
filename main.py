"""Point d'entrée : charge la configuration et lance le bot."""

import asyncio
import logging

from bot import YucaBot
from config import load_settings
from database import ProductRepository
from off_client import OpenFoodFactsClient


async def run() -> None:
    settings = load_settings()
    repository = ProductRepository(settings.database_path)
    off_client = OpenFoodFactsClient(settings.off_user_agent)
    bot = YucaBot(settings, repository, off_client)
    try:
        await bot.start(settings.discord_token)
    finally:
        await off_client.close()
        repository.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
