from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select, func, and_

from lora_dashboard.core.config import get_settings
from lora_dashboard.storage.models import Base, Sensor, Reading, Anomaly

settings = get_settings()
engine = create_async_engine(settings.database_url, echo=settings.debug)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:  # type: ignore[misc]
    async with async_session() as session:
        yield session


async def get_sensor_stats(db: AsyncSession, sensor_id: str, hours: int = 24) -> dict:
    """Get aggregate stats for a sensor over the given time window."""
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    result = await db.execute(
        select(
            func.count(Reading.id).label("count"),
            func.avg(Reading.temperature).label("avg_temp"),
            func.min(Reading.temperature).label("min_temp"),
            func.max(Reading.temperature).label("max_temp"),
            func.avg(Reading.humidity).label("avg_humidity"),
            func.avg(Reading.battery).label("avg_battery"),
        ).where(
            and_(Reading.sensor_id == sensor_id, Reading.timestamp >= cutoff)
        )
    )
    row = result.one()
    return {
        "reading_count": row.count,
        "avg_temp": round(row.avg_temp, 2) if row.avg_temp else None,
        "min_temp": round(row.min_temp, 2) if row.min_temp else None,
        "max_temp": round(row.max_temp, 2) if row.max_temp else None,
        "avg_humidity": round(row.avg_humidity, 2) if row.avg_humidity else None,
        "avg_battery": round(row.avg_battery, 2) if row.avg_battery else None,
    }


async def get_recent_readings(db: AsyncSession, sensor_id: str, limit: int = 100) -> list[Reading]:
    result = await db.execute(
        select(Reading)
        .where(Reading.sensor_id == sensor_id)
        .order_by(Reading.timestamp.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
