from lora_dashboard.ingest.receiver import parse_lora_payload


def test_parse_json_payload():
    data = parse_lora_payload('{"temp": 22.5, "hum": 65.3, "bat": 87.0, "rssi": -72}')
    assert data["temperature"] == 22.5
    assert data["humidity"] == 65.3
    assert data["battery"] == 87.0
    assert data["rssi"] == -72


def test_parse_csv_payload():
    data = parse_lora_payload("22.5,65.3,1013.2,87.0,-72")
    assert data["temperature"] == 22.5
    assert data["humidity"] == 65.3
    assert data["pressure"] == 1013.2
    assert data["battery"] == 87.0
    assert data["rssi"] == -72


def test_parse_partial_csv():
    data = parse_lora_payload("22.5,65.3")
    assert data["temperature"] == 22.5
    assert data["humidity"] == 65.3
    assert "pressure" not in data


def test_parse_invalid_payload():
    data = parse_lora_payload("not-valid-data")
    assert data == {}


def test_parse_json_alternate_keys():
    data = parse_lora_payload('{"temperature": 18.0, "humidity": 40.0}')
    assert data["temperature"] == 18.0
    assert data["humidity"] == 40.0
