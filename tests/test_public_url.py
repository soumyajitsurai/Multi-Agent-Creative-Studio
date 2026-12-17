from common.public_url import on_public_host, public_base


def test_laptop_stays_on_localhost(monkeypatch):
    monkeypatch.delenv("PUBLIC_URL", raising=False)
    monkeypatch.delenv("VERCEL_URL", raising=False)
    monkeypatch.delenv("VERCEL_ENV", raising=False)
    monkeypatch.delenv("VERCEL_PROJECT_PRODUCTION_URL", raising=False)
    assert public_base() == "http://localhost:8000"


def test_explicit_public_url_wins(monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "https://studio.example")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_URL", "creative-studio-abc.vercel.app")
    assert public_base() == "https://studio.example"


def test_production_uses_the_public_domain_not_the_deployment_host(monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "http://localhost:8000")
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv("VERCEL_URL", "creative-studio-ntgsruuv8-soumyajit-surais-projects.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "creative-studio-two-xi.vercel.app")
    assert public_base() == "https://creative-studio-two-xi.vercel.app"
    assert on_public_host("http://localhost:8000/a2a/strategist") == (
        "https://creative-studio-two-xi.vercel.app/a2a/strategist"
    )


def test_preview_uses_the_public_domain(monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "http://localhost:8000")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("VERCEL_URL", "creative-studio-abc.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "creative-studio-two-xi.vercel.app")
    assert public_base() == "https://creative-studio-two-xi.vercel.app"


def test_preview_without_a_public_domain_uses_the_deployment_host(monkeypatch):
    monkeypatch.setenv("PUBLIC_URL", "http://localhost:8000")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("VERCEL_URL", "creative-studio-abc.vercel.app")
    monkeypatch.delenv("VERCEL_PROJECT_PRODUCTION_URL", raising=False)
    assert public_base() == "https://creative-studio-abc.vercel.app"
