import pytest


@pytest.fixture(autouse=True)
def hide_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
