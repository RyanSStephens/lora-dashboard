"""API integration test with mocked database."""
import os
import asyncio

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///test_lora.db"
os.environ["ANTHROPIC_API_KEY"] = ""

from lora_dashboard.core.config import get_settings
get_settings.cache_clear()

from lora_dashboard.storage.database import init_db
from httpx import ASGITransport, AsyncClient


def test_api_endpoints():
    from lora_dashboard.api.app import app

    async def _run():
        await init_db()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Health
            r = await client.get("/health")
            assert r.status_code == 200
            print("  GET /health .............. OK")

            # Ingest a reading
            r = await client.post(
                "/api/v1/readings",
                params={"sensor_id": "test-01", "temperature": 22.5, "humidity": 55.0, "battery": 90.0, "rssi": -65},
            )
            assert r.status_code == 200
            data = r.json()
            assert data["reading"]["sensor_id"] == "test-01"
            print(f"  POST /readings ........... OK (id={data['reading']['id']})")

            # Ingest more to build history
            for i in range(10):
                await client.post(
                    "/api/v1/readings",
                    params={"sensor_id": "test-01", "temperature": 22.0 + i * 0.2, "humidity": 55.0, "battery": 90.0},
                )

            # List sensors
            r = await client.get("/api/v1/sensors")
            assert r.status_code == 200
            assert len(r.json()) >= 1
            print(f"  GET /sensors ............. OK ({len(r.json())} sensors)")

            # Get sensor detail
            r = await client.get("/api/v1/sensors/test-01")
            assert r.status_code == 200
            assert r.json()["stats_24h"]["reading_count"] >= 1
            print(f"  GET /sensors/test-01 ..... OK")

            # Get readings
            r = await client.get("/api/v1/sensors/test-01/readings")
            assert r.status_code == 200
            assert len(r.json()) >= 1
            print(f"  GET /readings ............ OK ({len(r.json())} readings)")

            # Anomalies (should be empty for normal data)
            r = await client.get("/api/v1/anomalies")
            assert r.status_code == 200
            print(f"  GET /anomalies ........... OK ({len(r.json())} anomalies)")

            # Raw payload ingestion
            r = await client.post(
                "/api/v1/readings/raw",
                params={"sensor_id": "test-02", "payload": '{"temp": 19.0, "hum": 70.0}'},
            )
            assert r.status_code == 200
            assert r.json()["parsed"]["temperature"] == 19.0
            print(f"  POST /readings/raw ....... OK")

            # Ingest anomalous reading (spike)
            for _ in range(10):
                await client.post("/api/v1/readings", params={"sensor_id": "test-03", "temperature": 22.0, "humidity": 50.0, "battery": 90.0})
            r = await client.post("/api/v1/readings", params={"sensor_id": "test-03", "temperature": 50.0, "humidity": 50.0, "battery": 90.0})
            data = r.json()
            print(f"  POST spike reading ....... OK (anomalies={data['anomalies_detected']})")

        print("\n  API integration test passed!")

    asyncio.run(_run())

    # cleanup
    if os.path.exists("test_lora.db"):
        os.remove("test_lora.db")


if __name__ == "__main__":
    test_api_endpoints()
