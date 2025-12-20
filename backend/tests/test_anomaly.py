from datetime import datetime
from unittest.mock import MagicMock

from lora_dashboard.storage.models import Reading
from lora_dashboard.ml.anomaly import check_threshold_anomalies


def _make_reading(sensor_id="sensor-01", temp=22.0, humidity=50.0, battery=90.0, rssi=-70, **kwargs):
    r = MagicMock(spec=Reading)
    r.id = kwargs.get("id", 1)
    r.sensor_id = sensor_id
    r.temperature = temp
    r.humidity = humidity
    r.battery = battery
    r.rssi = rssi
    r.pressure = kwargs.get("pressure")
    r.timestamp = kwargs.get("timestamp", datetime.utcnow())
    return r


def test_no_anomalies_normal_readings():
    readings = [_make_reading(temp=22.0 + i * 0.1) for i in range(10)]
    anomalies = check_threshold_anomalies(readings)
    assert len(anomalies) == 0


def test_temperature_spike_detected():
    # Normal readings around 22°C, then a spike to 35°C
    readings = [_make_reading(temp=35.0, id=1)]  # most recent
    readings += [_make_reading(temp=22.0 + i * 0.1, id=i+2) for i in range(10)]
    anomalies = check_threshold_anomalies(readings, temp_threshold=5.0)
    assert any(a["anomaly_type"] == "temperature_spike" for a in anomalies)


def test_low_battery_warning():
    readings = [_make_reading(battery=15.0)]
    readings += [_make_reading(battery=90.0) for _ in range(5)]
    anomalies = check_threshold_anomalies(readings)
    assert any(a["anomaly_type"] == "low_battery" for a in anomalies)


def test_critical_low_battery():
    readings = [_make_reading(battery=5.0)]
    readings += [_make_reading(battery=90.0) for _ in range(5)]
    anomalies = check_threshold_anomalies(readings)
    battery_anomaly = [a for a in anomalies if a["anomaly_type"] == "low_battery"]
    assert battery_anomaly[0]["severity"] == "critical"


def test_weak_signal():
    readings = [_make_reading(rssi=-110)]
    readings += [_make_reading(rssi=-70) for _ in range(5)]
    anomalies = check_threshold_anomalies(readings)
    assert any(a["anomaly_type"] == "weak_signal" for a in anomalies)


def test_too_few_readings():
    readings = [_make_reading() for _ in range(3)]
    anomalies = check_threshold_anomalies(readings)
    assert anomalies == []
