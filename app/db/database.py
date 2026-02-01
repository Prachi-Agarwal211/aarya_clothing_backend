from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy import text
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings


# Configure engine based on database type
if settings.Database_url.startswith("sqlite"):
    # SQLite specific configuration
    engine = create_engine(
        settings.Database_url,
        connect_args={"check_same_thread": False}
    )
else:
    # PostgreSQL configuration
    engine = create_engine(
        settings.Database_url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=3600,
    )


class Base(DeclarativeBase):
    pass


# Create tables on startup (for development only, use Alembic for production)
Base.metadata.create_all(engine)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def check_db_health(db: Session) -> bool:
    """
    Attempts to execute a minimal query to verify database connection.
    """
    try:
        db.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
