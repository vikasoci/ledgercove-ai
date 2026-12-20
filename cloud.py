"""Pinecone connection checks for the public demo. Never expose provider exceptions."""

import os
from functools import lru_cache
from dotenv import dotenv_values
from pinecone import Pinecone, ServerlessSpec


def config():
    env = dotenv_values(".env", interpolate=False)
    return (
        env.get("PINECONE_API_KEY", os.getenv("PINECONE_API_KEY")) or ""
    ).strip(), env.get("PINECONE_INDEX") or os.getenv(
        "PINECONE_INDEX"
    ) or "ledgercove-rag"


class SetupError(Exception):
    pass


def message(exc):
    if isinstance(exc, SetupError):
        return str(exc)
    return {
        "UnauthorizedError": "Pinecone rejected the API key (401). Update .env and test again.",
        "ForbiddenError": "Access denied. Check project permissions and plan limits.",
        "NotFoundError": "Index not found in this project.",
        "TooManyRequestsError": "Pinecone rate limit reached. Try again later.",
    }.get(
        type(exc).__name__,
        "Pinecone unavailable. Check connectivity and index permissions.",
    )


@lru_cache(maxsize=1)
def client(key):
    if not key:
        raise SetupError("Add PINECONE_API_KEY to .env and test again.")
    return Pinecone(api_key=key, timeout=8)


def connect(create=False):
    key, name = config()
    pc = client(key)
    if create:
        if name != "ledgercove-rag":
            raise SetupError("Create custom index names in the Pinecone console.")
        pc.create_index(
            name=name,
            dimension=384,
            metric="cosine",
            spec=ServerlessSpec(cloud="aws", region="us-east-1"),
            timeout=30,
        )
    info = pc.describe_index(name)
    if info.dimension != 384 or info.metric != "cosine":
        raise SetupError(
            "Incompatible index. Select a 384-dimensional cosine index in .env."
        )
    if not info.status.ready:
        raise SetupError("Index is provisioning. Refresh in a moment.")
    return pc.index(host=info.host)
