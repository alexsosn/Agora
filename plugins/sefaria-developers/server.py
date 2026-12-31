"""Local Sefaria documentation gateway with a closed tool list."""

import asyncio
import json
import re
from typing import Annotated, Literal

import credentials
import httpx
from pydantic import Field, StrictBool
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult

mcp = FastMCP("sefaria-developers")
Provider = Literal["sefaria"]


@mcp.tool()
def agora_auth_setup(provider: Provider = "sefaria"):
    """Open the local browser to save or replace a key. Never request a key in chat."""
    return credentials.start(provider)


@mcp.tool()
def agora_auth_remove(provider: Provider = "sefaria"):
    """Open a browser confirmation for deleting a stored key."""
    return credentials.start(provider, remove=True)


@mcp.tool()
def agora_auth_status(provider: Provider = "sefaria"):
    """Check storage only. This does not verify a credential."""
    return credentials.status(provider)


async def docs(name, arguments):
    async with (
        asyncio.timeout(45),
        streamablehttp_client("https://developers.sefaria.org/mcp") as (r, w, _),
        ClientSession(r, w) as c,
    ):
        await c.initialize()
        return await c.call_tool(
            name, {k: v for k, v in arguments.items() if v is not None}
        )


@mcp.tool(name="list-endpoints")
async def endpoints() -> CallToolResult:
    """List Sefaria API endpoints."""
    return await docs("list-endpoints", {})


@mcp.tool(name="search-endpoints")
async def find(pattern: str) -> CallToolResult:
    """Search Sefaria endpoint paths."""
    return await docs("search-endpoints", locals())


@mcp.tool(name="get-endpoint")
async def endpoint(
    path: str,
    method: str,
    requestBody: bool | None = None,
    responses: list[str] | None = None,
) -> CallToolResult:
    """Inspect an endpoint schema without making the request."""
    return await docs("get-endpoint", locals())


@mcp.tool()
async def search(query: str) -> CallToolResult:
    """Search Sefaria developer documentation."""
    return await docs("search", locals())


@mcp.tool()
async def fetch(
    id: str, format: Literal["original", "markdown"] | None = None
) -> CallToolResult:
    """Fetch a Sefaria documentation result by ID."""
    return await docs("fetch", locals())


@mcp.tool()
async def sefaria_read_text(reference: str):
    """Read one verse via the Sefaria REST API with the local key, e.g. Genesis 1:1."""
    return await read(reference)


async def read(reference, transport=None):
    if not re.fullmatch(
        r"[A-Za-z][A-Za-z ]{0,70} [1-9][0-9]{0,3}:[1-9][0-9]{0,3}", reference
    ):
        return {"error": "Expected a verse such as Genesis 1:1"}
    return await _request(reference=reference, transport=transport)


@mcp.tool()
async def sefaria_semantic_search(
    query: Annotated[str, Field(min_length=1, max_length=1000)],
    result_limit: Annotated[int, Field(strict=True, ge=1, le=10)] = 3,
    include_text: StrictBool = False,
):
    """Search Sefaria passages by meaning with the local key. Uses project quota. Returns metadata by default."""
    if not query.strip():
        return {"error": "Enter a search query"}
    return await _request(
        search_body={
            "query": query.strip(),
            "result_limit": result_limit,
            "include_text": include_text,
        }
    )


async def _request(*, reference=None, search_body=None, transport=None):
    state, key = credentials.credential("sefaria")
    if not key:
        return {
            "error": "Unlock credential store"
            if state == "unavailable"
            else "Run agora_auth_setup"
        }
    if not re.fullmatch(r"[!-~]{8,512}", key):
        return {"error": "Invalid credential format"}
    headers = {"x-api-key": key}
    try:
        async with httpx.AsyncClient(
            transport=transport, trust_env=False, follow_redirects=False, timeout=15
        ) as client:
            if search_body is not None:
                response = await client.post(
                    "https://www.sefaria.org/api/knn-search",
                    json=search_body,
                    headers=headers,
                    timeout=60,
                )
            else:
                url = "https://www.sefaria.org/api/v3/texts/" + reference.replace(
                    " ", "_"
                )
                response = await client.get(url, headers=headers)
            if response.status_code != 200:
                return {
                    "error": {
                        401: "Invalid credential",
                        403: "Insufficient permission",
                        429: "Rate limited",
                    }.get(response.status_code, "Request refused")
                }
            data = response.json()
            if (
                json.dumps(key, ensure_ascii=False)[1:-1]
                in json.dumps(data, ensure_ascii=False)
                or not isinstance(
                    data, (dict, list) if search_body is not None else dict
                )
                or "error" in data
            ):
                return {"error": "Unexpected API response"}
            return data
    except Exception:
        return {"error": "Sefaria request failed"}


if __name__ == "__main__":
    mcp.run()
