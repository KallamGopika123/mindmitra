from types import SimpleNamespace

from scripts import gemini_smoke_test


def test_smoke_test_requires_key_without_constructing_client(monkeypatch, capsys):
    monkeypatch.setattr(gemini_smoke_test, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_CHAT_MODEL", "test-model")

    def unexpected_client(api_key):
        raise AssertionError("Client must not be created.")

    monkeypatch.setattr(gemini_smoke_test, "create_gemini_client", unexpected_client)

    assert gemini_smoke_test.main() == 1
    assert "GEMINI_API_KEY is missing" in capsys.readouterr().out


def test_smoke_test_prints_response_but_not_key(monkeypatch, capsys):
    secret = "local-secret-sentinel"
    monkeypatch.setattr(gemini_smoke_test, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    monkeypatch.setenv("GEMINI_CHAT_MODEL", "test-model")

    class FakeModels:
        def generate_content(self, *, model, contents):
            assert model == "test-model"
            assert contents == gemini_smoke_test.PROMPT
            return SimpleNamespace(text="A language model predicts and generates text.")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(gemini_smoke_test, "create_gemini_client", lambda api_key: FakeClient())

    assert gemini_smoke_test.main() == 0
    output = capsys.readouterr().out
    assert "A language model predicts and generates text." in output
    assert secret not in output


def test_smoke_test_reports_safe_provider_diagnostics(monkeypatch, capsys):
    secret = "AQ.secret-sentinel-value"
    monkeypatch.setattr(gemini_smoke_test, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    monkeypatch.setenv("GEMINI_CHAT_MODEL", "test-model")

    class FakeAPIError(Exception):
        code = 503
        status = "UNAVAILABLE"
        message = f"Temporary outage; api_key={secret}"

    class FakeModels:
        def generate_content(self, *, model, contents):
            raise FakeAPIError()

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(gemini_smoke_test, "APIError", FakeAPIError)
    monkeypatch.setattr(gemini_smoke_test, "create_gemini_client", lambda api_key: FakeClient())

    assert gemini_smoke_test.main() == 1
    output = capsys.readouterr().out
    assert "Provider status: UNAVAILABLE" in output
    assert "Temporary outage; api_key=[REDACTED]" in output
    assert secret not in output


def test_smoke_test_explains_invalid_model(monkeypatch, capsys):
    monkeypatch.setattr(gemini_smoke_test, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("GEMINI_API_KEY", "local-secret-sentinel")
    monkeypatch.setenv("GEMINI_CHAT_MODEL", "missing-model")

    class FakeAPIError(Exception):
        code = 404
        status = "NOT_FOUND"
        message = "Model was not found."

    class FakeModels:
        def generate_content(self, *, model, contents):
            raise FakeAPIError()

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(gemini_smoke_test, "APIError", FakeAPIError)
    monkeypatch.setattr(gemini_smoke_test, "create_gemini_client", lambda api_key: FakeClient())

    assert gemini_smoke_test.main() == 1
    output = capsys.readouterr().out
    assert "HTTP 404" in output
    assert "model was not found or is unavailable" in output
    assert "missing-model" in output
    assert "local-secret-sentinel" not in output
