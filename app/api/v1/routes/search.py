from typing import Annotated, Optional, List

from fastapi import APIRouter, Depends, Query

from app.dependencies import get_meilisearch_service_dep
from app.services.meilisearch_service import MeilisearchService

router = APIRouter(tags=["Search"])
meilisearch_dependency = Annotated[MeilisearchService, Depends(get_meilisearch_service_dep)]


@router.get("/health")
def meilisearch_health_check(search_service: meilisearch_dependency):
    """Check Meilisearch health status"""
    return search_service.ping()


@router.get("/products")
def search_products(
    search_service: meilisearch_dependency,
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    category: Optional[str] = Query(None, description="Filter by category"),
    sort: Optional[str] = Query(None, description="Sort field (e.g., 'price:asc', 'name:desc')"),
):
    """Search products using Meilisearch"""
    filter_expr = None
    if category:
        filter_expr = f"category = '{category}'"

    sort_list = None
    if sort:
        sort_list = [sort]

    return search_service.search(
        query=q,
        limit=limit,
        offset=offset,
        filter_expr=filter_expr,
        sort=sort_list,
    )


@router.get("/suggest")
def suggest(
    search_service: meilisearch_dependency,
    text: str = Query(..., min_length=2),
    limit: int = Query(10, ge=1, le=50),
    category: Optional[str] = Query(None),
):
    """Get search suggestions"""
    return search_service.suggest(text=text, limit=limit, category=category)
