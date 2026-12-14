
import os

from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

from rag.ollama_config import (
    AI_PROVIDER,
    GROQ_MODEL,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
)


def create_chat_model(*, purpose: str, temperature: float):
    """Create a chat model using the configured local or cloud provider."""

    if purpose not in {"general", "evaluator", "verifier"}:
        raise ValueError(
            "purpose must be 'general', 'evaluator', or 'verifier'."
        )

    # Local development: Ollama
    if AI_PROVIDER == "ollama":
        if purpose == "general":
            return ChatOllama(
                model=OLLAMA_MODEL,
                base_url=OLLAMA_BASE_URL,
                temperature=temperature,
            )

        return ChatOllama(
            model=OLLAMA_MODEL,
            base_url=OLLAMA_BASE_URL,
            temperature=temperature,
            format="json",
            num_predict=384 if purpose == "evaluator" else 192,
            repeat_last_n=64,
            repeat_penalty=1.1,
        )

    # Cloud production: Groq
    if AI_PROVIDER == "groq":
        if not os.getenv("GROQ_API_KEY", "").strip():
            raise RuntimeError(
                "GROQ_API_KEY is required when AI_PROVIDER=groq."
            )

        if purpose == "general":
            return ChatGroq(
                model=GROQ_MODEL,
                temperature=temperature,
                reasoning_effort="low",
                model_kwargs={
                    "include_reasoning": False,
                },
            )

        return ChatGroq(
            model=GROQ_MODEL,
            temperature=temperature,
            max_tokens=384 if purpose == "evaluator" else 192,
            reasoning_effort="low",
            model_kwargs={
                "include_reasoning": False,
                "response_format": {"type": "json_object"},
            },
        )

    raise RuntimeError(f"Unsupported AI provider: {AI_PROVIDER}")
