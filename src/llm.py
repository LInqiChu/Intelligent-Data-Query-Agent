"""LLM and embedding factory. Reads environment variables and does not hardcode secrets."""

import os

from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel


def get_chat_model(model: str | None = None, temperature: float = 0.0) -> BaseChatModel:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        kwargs = {
            "model": model or os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
            "temperature": temperature,
            "google_api_key": os.getenv("GOOGLE_API_KEY"),
        }
        # Ask the model for JSON only when the installed version supports it.
        try:
            return ChatGoogleGenerativeAI(
                **kwargs,
                response_mime_type="application/json",
            )
        except TypeError:
            return ChatGoogleGenerativeAI(**kwargs)

    # openai / nvidia / deepseek all use an OpenAI-compatible API.
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(
        model=model or os.getenv("OPENAI_MODEL", "deepseek-ai/deepseek-v4-flash-0731"),
        temperature=temperature,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE"),
        max_tokens=int(os.getenv("OPENAI_MAX_TOKENS", "1024")),
    )


def get_embeddings() -> Embeddings:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    if provider == "gemini":
        from langchain_google_genai import GoogleGenerativeAIEmbeddings

        return GoogleGenerativeAIEmbeddings(
            model=os.getenv("GEMINI_EMBEDDING_MODEL", "models/text-embedding-004"),
            google_api_key=os.getenv("GOOGLE_API_KEY"),
        )

    # The NVIDIA chat endpoint usually has no embeddings. Keyword recall (--skip-rag) is the default.
    from langchain_openai import OpenAIEmbeddings

    return OpenAIEmbeddings(
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE"),
    )
