from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator
from datetime import datetime

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from lora_dashboard.core.config import get_settings
from lora_dashboard.storage.models import Sensor, Reading, Anomaly
from lora_dashboard.storage.database import init_db, get_db, get_sensor_stats, get_recent_readings
from lora_dashboard.ingest.receiver import ingest_reading, parse_lora_payload
from lora_dashboard.ml.anomaly import check_threshold_anomalies, analyze_anomaly_with_llm

logger = logging.getLogger(__name__)
settings = get_settings()

# Connected WebSocket clients
connected_clients: list[WebSocket] = []


async def broadcast(event: str, data: dict) -> None:
    """Broadcast an event to all connected WebSocket clients."""
    message = json.dumps({"event": event, "data": data, "timestamp": datetime.utcnow().isoformat()})
    disconnected = []
    for ws in connected_clients:
        try:
            await ws.send_text(message)
        except Exception:
            disconnected.append(ws)
    for ws in disconnected:
        connected_clients.remove(ws)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    await init_db()
    yield


app = FastAPI(
    title="LoRa Sensor Dashboard",
    description="Real-time LoRa sensor mesh monitoring with LLM anomaly detection",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Health ---

@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Sensor).where(Sensor.active == True))
    sensor_count = len(list(result.scalars().all()))
    return {"status": "ok", "active_sensors": sensor_count}


# --- WebSocket ---

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    logger.info("WebSocket client connected (%d total)", len(connected_clients))
    try:
        while True:
            # Keep connection alive, handle incoming messages
            data = await websocket.receive_text()
            # Clients can send ping
            if data == "ping":
                await websocket.send_text(json.dumps({"event": "pong"}))
    except WebSocketDisconnect:
        connected_clients.remove(websocket)
        logger.info("WebSocket client disconnected (%d remaining)", len(connected_clients))


# --- Ingest ---

@app.post("/api/v1/readings")
async def post_reading(
    sensor_id: str,
    temperature: float | None = None,
    humidity: float | None = None,
    pressure: float | None = None,
    battery: float | None = None,
    rssi: int | None = None,
    db: AsyncSession = Depends(get_db),
):
    """Ingest a sensor reading via HTTP."""
    reading = await ingest_reading(
        db, sensor_id,
        temperature=temperature, humidity=humidity,
        pressure=pressure, battery=battery, rssi=rssi,
    )

    reading_data = {
        "id": reading.id,
        "sensor_id": reading.sensor_id,
        "temperature": reading.temperature,
        "humidity": reading.humidity,
        "pressure": reading.pressure,
        "battery": reading.battery,
        "rssi": reading.rssi,
        "timestamp": reading.timestamp.isoformat(),
    }

    # Broadcast to WebSocket clients
    await broadcast("reading", reading_data)

    # Check for anomalies
    recent = await get_recent_readings(db, sensor_id, limit=50)
    anomalies = check_threshold_anomalies(recent)

    for anomaly_data in anomalies:
        # Get LLM analysis
        llm_analysis = await analyze_anomaly_with_llm(anomaly_data, recent)

        anomaly = Anomaly(
            sensor_id=anomaly_data["sensor_id"],
            anomaly_type=anomaly_data["anomaly_type"],
            severity=anomaly_data["severity"],
            description=anomaly_data["description"],
            llm_analysis=llm_analysis,
            reading_id=anomaly_data.get("reading_id"),
        )
        db.add(anomaly)
        await db.commit()
        await db.refresh(anomaly)

        await broadcast("anomaly", {
            "id": anomaly.id,
            "sensor_id": anomaly.sensor_id,
            "type": anomaly.anomaly_type,
            "severity": anomaly.severity,
            "description": anomaly.description,
            "analysis": anomaly.llm_analysis,
        })

    return {"reading": reading_data, "anomalies_detected": len(anomalies)}


@app.post("/api/v1/readings/raw")
async def post_raw_reading(
    sensor_id: str,
    payload: str,
    db: AsyncSession = Depends(get_db),
):
    """Ingest a raw LoRa payload."""
    parsed = parse_lora_payload(payload)
    reading = await ingest_reading(
        db, sensor_id, raw_payload=payload, **parsed,
    )
    return {"reading_id": reading.id, "parsed": parsed}


# --- Query ---

@app.get("/api/v1/sensors")
async def list_sensors(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Sensor).order_by(Sensor.name))
    sensors = []
    for s in result.scalars():
        sensors.append({
            "id": s.id,
            "name": s.name,
            "location": s.location,
            "sensor_type": s.sensor_type,
            "last_seen": s.last_seen.isoformat() if s.last_seen else None,
            "active": s.active,
        })
    return sensors


@app.get("/api/v1/sensors/{sensor_id}")
async def get_sensor(sensor_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    sensor = result.scalar_one_or_none()
    if not sensor:
        raise HTTPException(404, "Sensor not found")

    stats = await get_sensor_stats(db, sensor_id)
    return {
        "id": sensor.id,
        "name": sensor.name,
        "location": sensor.location,
        "last_seen": sensor.last_seen.isoformat() if sensor.last_seen else None,
        "stats_24h": stats,
    }


@app.get("/api/v1/sensors/{sensor_id}/readings")
async def get_readings(
    sensor_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    readings = await get_recent_readings(db, sensor_id, limit)
    return [
        {
            "id": r.id,
            "temperature": r.temperature,
            "humidity": r.humidity,
            "pressure": r.pressure,
            "battery": r.battery,
            "rssi": r.rssi,
            "timestamp": r.timestamp.isoformat(),
        }
        for r in readings
    ]


@app.get("/api/v1/anomalies")
async def list_anomalies(
    sensor_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    query = select(Anomaly).order_by(Anomaly.created_at.desc()).limit(limit)
    if sensor_id:
        query = query.where(Anomaly.sensor_id == sensor_id)
    result = await db.execute(query)
    return [
        {
            "id": a.id,
            "sensor_id": a.sensor_id,
            "type": a.anomaly_type,
            "severity": a.severity,
            "description": a.description,
            "analysis": a.llm_analysis,
            "acknowledged": a.acknowledged,
            "created_at": a.created_at.isoformat(),
        }
        for a in result.scalars()
    ]


@app.put("/api/v1/anomalies/{anomaly_id}/acknowledge")
async def acknowledge_anomaly(anomaly_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Anomaly).where(Anomaly.id == anomaly_id))
    anomaly = result.scalar_one_or_none()
    if not anomaly:
        raise HTTPException(404, "Anomaly not found")
    anomaly.acknowledged = True
    await db.commit()
    return {"acknowledged": anomaly_id}
