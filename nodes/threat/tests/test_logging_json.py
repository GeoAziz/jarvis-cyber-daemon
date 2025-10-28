import json

from shared.logging import configure_logging


def test_json_logging_includes_service_and_nodeid(capsys):
    # Configure a bound logger and emit a single message
    logger = configure_logging("threat", "threat-1", level="INFO")
    logger.info("testing structured logging")

    captured = capsys.readouterr()
    out = captured.out.strip()
    assert out, "No log output captured"

    # Loguru may output multiple lines; parse the last as JSON
    last_line = out.splitlines()[-1]
    data = json.loads(last_line)

    # Check for expected bound fields
    assert data.get("service") == "threat"
    assert data.get("node_id") == "threat-1"
    assert "message" in data
