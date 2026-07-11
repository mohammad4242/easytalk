from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

# echo=False in normal use; flip to True temporarily if you need to see generated SQL.
engine = create_async_engine(settings.database_url, echo=False)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncSession:
    """FastAPI dependency: yields a DB session per request, closes it after."""
    async with async_session_factory() as session:
        yield session
