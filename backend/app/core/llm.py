"""
Unified LLM and embedding client factory.

Switches between standard OpenAI (dev / demo / pre-Azure) and Azure OpenAI
(production with UAE North data residency) based on the USE_AZURE_OPENAI flag.

Code throughout the app calls these factories instead of instantiating
clients directly, so flipping the env flag swaps providers with no code
changes.
"""

from __future__ import annotations

from backend.app.core.config import get_settings


def get_chat_llm(temperature: float = 0, max_retries: int = 3):
    """
    Return a LangChain chat model for the configured provider.

    Returns:
        AzureChatOpenAI instance when settings.use_azure_openai is True,
        otherwise ChatOpenAI.
    """
    settings = get_settings()

    if settings.use_azure_openai:
        from langchain_openai import AzureChatOpenAI
        if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
            raise RuntimeError(
                "USE_AZURE_OPENAI=true but AZURE_OPENAI_ENDPOINT or "
                "AZURE_OPENAI_API_KEY is missing."
            )
        return AzureChatOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            azure_deployment=settings.azure_openai_gpt4o_deployment,
            temperature=temperature,
            max_retries=max_retries,
        )

    from langchain_openai import ChatOpenAI
    if not settings.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is missing. Set it in .env or set "
            "USE_AZURE_OPENAI=true with Azure credentials."
        )
    kwargs: dict = {
        "api_key": settings.openai_api_key,
        "model": settings.openai_model,
        "temperature": temperature,
        "max_retries": max_retries,
    }
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    return ChatOpenAI(**kwargs)


def get_embedding_client():
    """
    Return a low-level async embedding client + model name tuple.

    Returns:
        (client, model_name) where client has `.embeddings.create(input=..., model=...)`
        compatible with both AsyncOpenAI and AsyncAzureOpenAI.
    """
    settings = get_settings()

    if settings.use_azure_openai:
        from openai import AsyncAzureOpenAI
        client = AsyncAzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
        )
        return client, settings.azure_openai_embedding_deployment

    from openai import AsyncOpenAI
    kwargs: dict = {"api_key": settings.openai_api_key}
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    client = AsyncOpenAI(**kwargs)
    return client, settings.openai_embedding_model
