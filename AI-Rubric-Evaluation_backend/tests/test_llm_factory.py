import pytest

from rag import llm_factory


@pytest.fixture
def capture_models(monkeypatch):
    captured = {}

    def fake_ollama(**kwargs):
        captured["ollama"] = kwargs
        return "ollama-model"

    def fake_groq(**kwargs):
        captured["groq"] = kwargs
        return "groq-model"

    monkeypatch.setattr(llm_factory, "ChatOllama", fake_ollama)
    monkeypatch.setattr(llm_factory, "ChatGroq", fake_groq)

    return captured


@pytest.mark.parametrize(
    ("purpose", "expected_tokens"),
    [
        ("evaluator", 384),
        ("verifier", 192),
    ],
)
def test_ollama_json_models_preserve_local_configuration(
    monkeypatch, capture_models, purpose, expected_tokens
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "ollama")

    result = llm_factory.create_chat_model(
        purpose=purpose,
        temperature=0,
    )

    assert result == "ollama-model"
    assert capture_models["ollama"] == {
        "model": llm_factory.OLLAMA_MODEL,
        "base_url": llm_factory.OLLAMA_BASE_URL,
        "temperature": 0,
        "format": "json",
        "num_predict": expected_tokens,
        "repeat_last_n": 64,
        "repeat_penalty": 1.1,
    }


def test_ollama_general_model_configuration(
    monkeypatch, capture_models
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "ollama")

    result = llm_factory.create_chat_model(
        purpose="general",
        temperature=0.1,
    )

    assert result == "ollama-model"
    assert capture_models["ollama"] == {
        "model": llm_factory.OLLAMA_MODEL,
        "base_url": llm_factory.OLLAMA_BASE_URL,
        "temperature": 0.1,
    }


def test_groq_general_model_configuration(
    monkeypatch, capture_models
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-only-placeholder")

    result = llm_factory.create_chat_model(
        purpose="general",
        temperature=0.1,
    )

    assert result == "groq-model"
    assert capture_models["groq"] == {
        "model": llm_factory.GROQ_MODEL,
        "temperature": 0.1,

        "reasoning_effort": "low",
        "model_kwargs": {
            "include_reasoning": False,
        },
    }


@pytest.mark.parametrize(
    ("purpose", "expected_tokens"),
    [
        ("evaluator", 384),
        ("verifier", 192),
    ],
)
def test_groq_json_model_configuration(
    monkeypatch, capture_models, purpose, expected_tokens
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-only-placeholder")

    result = llm_factory.create_chat_model(
        purpose=purpose,
        temperature=0,
    )

    assert result == "groq-model"
    assert capture_models["groq"] == {
        "model": llm_factory.GROQ_MODEL,
        "temperature": 0,
        "max_tokens": expected_tokens,

       "reasoning_effort": "low",
        "model_kwargs": {
            "include_reasoning": False,
            "response_format": {"type": "json_object"},
        },
    }


def test_groq_requires_api_key_without_exposing_secret(
    monkeypatch, capture_models
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(RuntimeError) as error:
        llm_factory.create_chat_model(
            purpose="evaluator",
            temperature=0,
        )

    assert str(error.value) == (
        "GROQ_API_KEY is required when AI_PROVIDER=groq."
    )
    assert "groq" not in capture_models


def test_factory_rejects_unsupported_purpose(
    monkeypatch, capture_models
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "ollama")

    with pytest.raises(ValueError, match="purpose must be"):
        llm_factory.create_chat_model(
            purpose="unsupported",
            temperature=0,
        )

    assert not capture_models


def test_factory_rejects_unsupported_provider(
    monkeypatch, capture_models
):
    monkeypatch.setattr(llm_factory, "AI_PROVIDER", "unsupported")

    with pytest.raises(
        RuntimeError, match="Unsupported AI provider"
    ):
        llm_factory.create_chat_model(
            purpose="general",
            temperature=0,
        )

    assert not capture_models
