from decimal import Decimal
from typing import List, Dict, Any

from meilisearch import Client

from app.core.logger import logger
from app.db.database import SessionLocal
from app.models.product import Product
from sqlalchemy import select
from sqlalchemy.orm import selectinload


def create_product_index(client: Client):
    """Create and configure products index in Meilisearch"""
    try:
        # Check if index exists and delete it for fresh start
        indexes = client.get_indexes()
        index_names = [idx.uid for idx in indexes["results"]]

        if "products" in index_names:
            client.index("products").delete()
            logger.info("Deleted old 'products' index")

        # Create new index
        client.create_index(uid="products", options={"primaryKey": "id"})
        logger.info("Created fresh 'products' index")

        # Configure settings
        client.index("products").update_settings({
            "searchableAttributes": ["name", "description", "category"],
            "filterableAttributes": ["category", "price", "in_stock", "category_id"],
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
        logger.info("Configured Meilisearch index settings")

    except Exception as e:
        logger.error(f"Failed to create product index: {e}")
        raise


def get_all_products() -> List[Product]:
    """Fetch all products from database"""
    with SessionLocal() as db:
        stmt = select(Product).options(selectinload(Product.category))
        return db.scalars(stmt).all()


def bulk_index_products(client: Client):
    """Populate Meilisearch index from existing products"""
    try:
        products = get_all_products()

        if not products:
            logger.info("No products to index")
            return

        documents = []
        for p in products:
            doc = {
                "id": p.id,
                "name": p.name,
                "description": p.description or "",
                "category": p.category.name if p.category else None,
                "category_id": p.category_id,
                "price": float(p.price) if isinstance(p.price, Decimal) else p.price,
                "in_stock": p.in_stock,
                "slug": p.slug,
                "sku": p.sku,
                "image_url": p.image_url,
                "is_active": p.is_active,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            documents.append(doc)

        # Add documents in batches
        client.index("products").add_documents(documents)
        logger.info(f"Indexed {len(documents)} products into Meilisearch!")

    except Exception as e:
        logger.error(f"Failed to bulk index products: {e}")
        raise


def index_single_product(client: Client, product: Product):
    """Index a single product"""
    try:
        doc = {
            "id": product.id,
            "name": product.name,
            "description": product.description or "",
            "category": product.category.name if product.category else None,
            "category_id": product.category_id,
            "price": float(product.price) if isinstance(product.price, Decimal) else product.price,
            "in_stock": product.in_stock,
            "slug": product.slug,
            "sku": product.sku,
            "image_url": product.image_url,
            "is_active": product.is_active,
            "created_at": product.created_at.isoformat() if product.created_at else None,
        }
        client.index("products").add_documents([doc])
        logger.info(f"Indexed product {product.id} into Meilisearch")
    except Exception as e:
        logger.error(f"Failed to index product {product.id}: {e}")


def delete_product_from_index(client: Client, product_id: int):
    """Delete a product from Meilisearch index"""
    try:
        client.index("products").delete_document(str(product_id))
        logger.info(f"Deleted product {product_id} from Meilisearch")
    except Exception as e:
        logger.error(f"Failed to delete product {product_id} from index: {e}")
