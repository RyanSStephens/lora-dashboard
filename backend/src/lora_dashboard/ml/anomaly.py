from __future__ import annotations

import logging
from datetime import datetime, timedelta

import anthropic

from lora_dashboard.core.config import get_settings
from lora_dashboard.storage.models import Reading, Anomaly

logger = logging.getLogger(__name__)


def check_threshold_anomalies(
    readings: list[Reading],
    temp_threshold: float = 5.0,
    humidity_threshold: float = 15.0,
) -> list[dict]:
    """Simple statistical anomaly detection — flag readings that deviate from recent mean."""
    if len(readings) < 5:
        return []

    anomalies = []

    # Calculate recent stats
    temps = [r.temperature for r in readings if r.temperature is not None]
    humids = [r.humidity for r in readings if r.humidity is not None]

    if temps:
        avg_temp = sum(temps) / len(temps)
        latest = readings[0]  # most recent
        if latest.temperature is not None:
            deviation = abs(latest.temperature - avg_temp)
            if deviation > temp_threshold:
                anomalies.append({
                    "sensor_id": latest.sensor_id,
                    "anomaly_type": "temperature_spike" if latest.temperature > avg_temp else "temperature_drop",
                    "severity": "critical" if deviation > temp_threshold * 2 else "warning",
                    "description": f"Temperature {latest.temperature:.1f}°C deviates {deviation:.1f}° from mean {avg_temp:.1f}°C",
                    "reading_id": latest.id,
                })

    if humids:
        avg_humid = sum(humids) / len(humids)
        latest = readings[0]
        if latest.humidity is not None:
            deviation = abs(latest.humidity - avg_humid)
            if deviation > humidity_threshold:
                anomalies.append({
                    "sensor_id": latest.sensor_id,
                    "anomaly_type": "humidity_anomaly",
                    "severity": "warning",
                    "description": f"Humidity {latest.humidity:.1f}% deviates {deviation:.1f}% from mean {avg_humid:.1f}%",
                    "reading_id": latest.id,
                })

    # Check for battery warnings
    latest = readings[0]
    if latest.battery is not None and latest.battery < 20.0:
        severity = "critical" if latest.battery < 10.0 else "warning"
        anomalies.append({
            "sensor_id": latest.sensor_id,
            "anomaly_type": "low_battery",
            "severity": severity,
            "description": f"Battery at {latest.battery:.1f}%",
            "reading_id": latest.id,
        })

    # Check for signal degradation
    if latest.rssi is not None and latest.rssi < -100:
        anomalies.append({
            "sensor_id": latest.sensor_id,
            "anomaly_type": "weak_signal",
            "severity": "info",
            "description": f"RSSI at {latest.rssi} dBm — signal is weak",
            "reading_id": latest.id,
        })

    return anomalies


async def analyze_anomaly_with_llm(anomaly_data: dict, recent_readings: list[Reading]) -> str:
    """Use Claude to provide a natural language analysis of the anomaly."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        return "LLM analysis unavailable — no API key configured."

    # Build context from recent readings
    readings_context = []
    for r in recent_readings[:20]:
        readings_context.append(
            f"  {r.timestamp.isoformat()}: temp={r.temperature}°C hum={r.humidity}% "
            f"bat={r.battery}% rssi={r.rssi}dBm"
        )

    prompt = f"""Analyze this sensor anomaly:

Anomaly: {anomaly_data['anomaly_type']}
Severity: {anomaly_data['severity']}
Description: {anomaly_data['description']}
Sensor: {anomaly_data['sensor_id']}

Recent readings (newest first):
{chr(10).join(readings_context)}

Provide a brief (2-3 sentence) analysis:
1. What likely caused this anomaly?
2. Is it a real concern or likely a sensor glitch?
3. What action, if any, should be taken?"""

    try:
        client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        response = await client.messages.create(
            model=settings.llm_model,
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text
    except Exception as e:
        logger.error("LLM analysis failed: %s", e)
        return f"LLM analysis failed: {e}"
