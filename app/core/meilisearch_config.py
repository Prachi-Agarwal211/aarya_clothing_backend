import asyncio
from meilisearch import Client
from meilisearch.errors import MeilisearchApiError, MeilisearchCommunicationError

from app.core.config import settings
from app.core.logger import logger

meili_client: Client | None = None


def get_meili_client() -> Client:
    """Get or create Meilisearch client"""
    global meili_client

    if meili_client is None:
        logger.info("Initializing Meilisearch client...")

        url = settings.MEILISEARCH_URL or "http://meilisearch:7700"
        api_key = settings.MEILISEARCH_API_KEY or None

        meili_client = Client(url, api_key)

        # Wait for Meilisearch to be ready
        max_retries = 10
        for attempt in range(max_retries):
            try:
                logger.info(f"Meilisearch health check attempt {attempt + 1}/{max_retries}...")
                health = meili_client.health()
                if health.status == "available":
                    logger.info("Meilisearch connected successfully")
                    return meili_client
            except MeilisearchCommunicationError as e:
                logger.warning(f"Meilisearch not ready yet: {e}")
            except Exception as e:
                logger.warning(f"Meilisearch connection attempt failed: {e}")

            if attempt < max_retries - 1:
                asyncio.run(asyncio.sleep(2))

        logger.error("Meilisearch connection failed after retries")
        meili_client = None
        raise RuntimeError("Meilisearch connection failed")

    return meili_client


def close_meili_client():
    """Close Meilisearch client"""
    global meili_client
    if meili_client:
        # Meilisearch client doesn't have explicit close method
        # It uses HTTP connections that are closed automatically
        logger.info("Meilisearch client cleanup")
        meili_client = None
