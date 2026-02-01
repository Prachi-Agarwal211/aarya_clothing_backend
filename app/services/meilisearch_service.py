from typing import Any, Dict, List, Optional
from meilisearch import Client
from meilisearch.errors import MeilisearchApiError, MeilisearchCommunicationError
from fastapi import HTTPException, status

from app.core.logger import logger


class MeilisearchService:
    INDEX = "products"

    def __init__(self, client: Client):
        self.client = client

    def ping(self):
        """Check Meilisearch health"""
        try:
            health = self.client.health()
            stats = self.client.get_stats()
            return {
                "status": "healthy" if health.status == "available" else "unhealthy",
                "meilisearch_status": health.status,
                "indexes": list(stats.indexes.keys()),
            }
        except MeilisearchCommunicationError as e:
            logger.error(f"Meilisearch unreachable: {e}")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="meilisearch unreachable",
            )
        except Exception as e:
            logger.exception("Unexpected error during Meilisearch ping")
            raise HTTPException(status_code=500, detail="Internal Meilisearch error")

    def search(
        self,
        query: str,
        index: str = INDEX,
        limit: int = 20,
        offset: int = 0,
        filter_expr: Optional[str] = None,
        sort: Optional[List[str]] = None,
    ):
        """Search products in Meilisearch"""
        if limit > 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Maximum limit is 100"
            )

        try:
            search_params = {
                "limit": limit,
                "offset": offset,
                "attributesToHighlight": ["name", "description"],
                "highlightPreTag": "<em>",
                "highlightPostTag": "</em>",
            }

            if filter_expr:
                search_params["filter"] = filter_expr
            if sort:
                search_params["sort"] = sort

            result = self.client.index(index).search(query, search_params)

            return {
                "total": result["estimatedTotalHits"],
                "processingTimeMs": result["processingTimeMs"],
                "results": [
                    {
                        "id": hit["id"],
                        "data": {k: v for k, v in hit.items() if k != "_formatted"},
                        "highlight": hit.get("_formatted", {}),
                    }
                    for hit in result["hits"]
                ],
            }

        except MeilisearchApiError as e:
            if e.code == "index_not_found":
                raise HTTPException(status_code=404, detail=f"Index '{index}' not found")
            logger.error(f"Meilisearch search error: {e}")
            raise HTTPException(status_code=400, detail=f"Search error: {e.message}")
        except MeilisearchCommunicationError as e:
            logger.error(f"Meilisearch connection failed during search: {e}")
            raise HTTPException(
                status_code=503, detail="Search temporarily unavailable"
            )
        except Exception as e:
            logger.exception("Unexpected error in search")
            raise HTTPException(status_code=500, detail="Search failed")

    def suggest(self, text: str, limit: int = 10, category: Optional[str] = None) -> List[str]:
        """Get search suggestions"""
        if not text or len(text.strip()) < 2:
            return []

        try:
            # Use search with limit for suggestions
            search_params = {
                "limit": limit,
                "attributesToRetrieve": ["name"],
            }

            if category:
                search_params["filter"] = f"category = '{category}'"

            result = self.client.index(self.INDEX).search(text.strip(), search_params)
            return [hit["name"] for hit in result["hits"]]
        except Exception as e:
            logger.warning(f"Suggestion failed: {e}")
            return []

    def index_product(self, product_data: Dict[str, Any], index: str = INDEX):
        """Index a single product"""
        try:
            self.client.index(index).add_documents([product_data])
        except Exception as e:
            logger.error(f"Failed to index product: {e}")
            raise

    def index_products(self, products: List[Dict[str, Any]], index: str = INDEX):
        """Bulk index products"""
        try:
            self.client.index(index).add_documents(products)
            logger.info(f"Indexed {len(products)} products into Meilisearch")
        except Exception as e:
            logger.error(f"Failed to bulk index products: {e}")
            raise

    def delete_product(self, product_id: int, index: str = INDEX):
        """Delete a product from index"""
        try:
            self.client.index(index).delete_document(str(product_id))
        except Exception as e:
            logger.error(f"Failed to delete product from index: {e}")

    def create_index(self, index: str = INDEX, primary_key: str = "id"):
        """Create a new index with default settings"""
        try:
            # Check if index exists
            indexes = self.client.get_indexes()
            index_names = [idx.uid for idx in indexes["results"]]

            if index in index_names:
                logger.info(f"Index '{index}' already exists")
                return

            # Create new index
            self.client.create_index(uid=index, options={"primaryKey": primary_key})
            logger.info(f"Created Meilisearch index: {index}")

            # Configure search settings
            self.client.index(index).update_settings({
                "searchableAttributes": ["name", "description", "category"],
                "filterableAttributes": ["category", "price", "in_stock"],
                "sortableAttributes": ["price", "name", "created_at"],
                "rankingRules": [
                    "words",
                    "typo",
                    "proximity",
                    "attribute",
                    "sort",
                    "exactness",
                ],
            })
            logger.info(f"Configured settings for index: {index}")

        except Exception as e:
            logger.error(f"Failed to create index: {e}")
            raise
