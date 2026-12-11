
import json

import httpx

from openai import (
    RateLimitError,
    InternalServerError,
    APIConnectionError,
)

from langchain_openai import ChatOpenAI

from app.config import settings


# --------------------------------------------------
# CLOUDFLARE AI GATEWAY CONFIGURATION
# --------------------------------------------------

CLOUDFLARE_GROQ_URL = (
    "https://gateway.ai.cloudflare.com/v1/"
    f"{settings.CLOUDFLARE_ACCOUNT_ID}/"
    f"{settings.CLOUDFLARE_GATEWAY_ID}/groq"
)

# All three aliases use the same Groq model.
# Each alias points to a different stored Groq API key.
GROQ_KEY_ALIASES = [
    "default",
    "groq-2",
    "groq-3",
]

GROQ_MODEL = settings.GROQ_MODEL


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------
# ChatOpenAI normally adds an Authorization header
# using its api_key argument.
#
# Cloudflare BYOK supplies the provider key itself.
# Therefore, remove the provider Authorization header
# before sending the request to Cloudflare.


def remove_provider_auth(request: httpx.Request):
    request.headers.pop("Authorization", None)


async def remove_provider_auth_async(request: httpx.Request):
    request.headers.pop("Authorization", None)


http_client = httpx.Client(
    event_hooks={
        "request": [remove_provider_auth]
    },
    timeout=60.0,
)

http_async_client = httpx.AsyncClient(
    event_hooks={
        "request": [remove_provider_auth_async]
    },
    timeout=60.0,
)


# --------------------------------------------------
# CLOUDFLARE HEADERS
# --------------------------------------------------

def create_cloudflare_headers(
    alias: str,
    feature: str = "rag"
):
    return {
        "cf-aig-authorization": (
            f"Bearer {settings.CLOUDFLARE_API_TOKEN}"
        ),

        "cf-aig-byok-alias": alias,

        "cf-aig-metadata": json.dumps({
            "feature": feature,
            "environment": "production",
            "application": "advanced-rag",
        }),
    }


# --------------------------------------------------
# CREATE GROQ CLIENT FOR EACH STORED KEY
# --------------------------------------------------

def create_groq_client(
    alias: str,
    feature: str = "rag"
) -> ChatOpenAI:

    return ChatOpenAI(
        # Placeholder only: the HTTP hook removes
        # its Authorization header before transmission.
        api_key="cloudflare-byo-key",

        base_url=CLOUDFLARE_GROQ_URL,

        model=GROQ_MODEL,

        temperature=0,

        max_retries=2,

        default_headers=create_cloudflare_headers(
            alias=alias,
            feature=feature,
        ),

        http_client=http_client,

        http_async_client=http_async_client,
    )


# --------------------------------------------------
# LANGCHAIN FALLBACK POOL
# --------------------------------------------------

def get_langchain_llm(feature: str = "rag"):

    clients = [
        create_groq_client(alias, feature)
        for alias in GROQ_KEY_ALIASES
    ]

    primary = clients[0]

    # Key 1 -> Key 2 -> Key 3
    return primary.with_fallbacks(
        clients[1:],
        exceptions_to_handle=(
            RateLimitError,
            InternalServerError,
            APIConnectionError,
        ),
    )


# --------------------------------------------------
# CACHE STATUS
# --------------------------------------------------

def extract_cache_status(response) -> str:
    """
    Extract cache status if HTTP headers are available
    in the LangChain response metadata.
    """

    metadata = getattr(response, "response_metadata", {}) or {}

    headers = metadata.get("headers", {})

    status = headers.get(
        "cf-aig-cache-status",
        ""
    )

    return status.upper() if status else "UNKNOWN"
