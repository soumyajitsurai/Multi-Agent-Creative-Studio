import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_missing_agent_token_names_the_setting(monkeypatch):
    monkeypatch.delenv("AGENT_TOKEN", raising=False)
    with pytest.raises(RuntimeError) as exc:
        with TestClient(app):
            pass
    message = str(exc.value)
    assert "AGENT_TOKEN" in message
    assert "test-token" not in message
