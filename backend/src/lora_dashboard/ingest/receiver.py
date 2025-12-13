from __future__ import annotations

import json
import logging
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from lora_dashboard.storage.models import Sensor, Reading

logger = logging.getLogger(__name__)


async def ingest_reading(
    db: AsyncSession,
    sensor_id: str,
    temperature: float | None = None,
    humidity: float | None = None,
    pressure: float | None = None,
    battery: float | None = None,
    rssi: int | None = None,
    raw_payload: str = "",
) -> Reading:
    """Ingest a single sensor reading."""
    # Upsert sensor
    from sqlalchemy import select
    result = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    sensor = result.scalar_one_or_none()

    if sensor is None:
        sensor = Sensor(id=sensor_id, name=f"Sensor {sensor_id}", active=True)
        db.add(sensor)

    sensor.last_seen = datetime.utcnow()

    reading = Reading(
        sensor_id=sensor_id,
        temperature=temperature,
        humidity=humidity,
        pressure=pressure,
        battery=battery,
        rssi=rssi,
        raw_payload=raw_payload,
    )
    db.add(reading)
    await db.commit()
    await db.refresh(reading)

    logger.debug("Ingested reading %d from sensor %s", reading.id, sensor_id)
    return reading


def parse_lora_payload(payload: str) -> dict:
    """Parse a LoRa packet payload into structured sensor data.

    Supports JSON payloads and a simple CSV format:
    temperature,humidity,pressure,battery,rssi
    """
    # Try JSON first
    try:
        data = json.loads(payload)
        return {
            "temperature": data.get("temp") or data.get("temperature"),
            "humidity": data.get("hum") or data.get("humidity"),
            "pressure": data.get("pres") or data.get("pressure"),
            "battery": data.get("bat") or data.get("battery"),
            "rssi": data.get("rssi"),
        }
    except (json.JSONDecodeError, TypeError):
        pass

    # Try CSV format
    parts = payload.strip().split(",")
    result: dict = {}
    fields = ["temperature", "humidity", "pressure", "battery", "rssi"]
    for i, field in enumerate(fields):
        if i < len(parts) and parts[i].strip():
            try:
                val = float(parts[i].strip())
                result[field] = int(val) if field == "rssi" else val
            except ValueError:
                pass
    return result
