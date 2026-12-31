import json
import unittest
from unittest.mock import patch

import httpx
import server


class Boundary(unittest.IsolatedAsyncioTestCase):
    async def test_allowlist(self):
        tools = {t.name for t in await server.mcp.list_tools()}
        self.assertEqual(
            tools,
            {
                "list-endpoints",
                "search-endpoints",
                "get-endpoint",
                "search",
                "fetch",
                "agora_auth_setup",
                "agora_auth_status",
                "agora_auth_remove",
                "sefaria_read_text",
                "sefaria_semantic_search",
            },
        )

    async def test_read(self):
        secret = "synthetic-secret"
        seen = []

        def handler(req):
            seen.append((req.method, str(req.url), req.headers["x-api-key"]))
            return httpx.Response(
                code, json=payload, headers={"Location": "https://example.org"}
            )

        transport = httpx.MockTransport(handler)
        with patch.object(
            server.credentials, "credential", return_value=("stored", secret)
        ) as store:
            for bad in [
                "https://evil",
                "//user@host:80",
                "../",
                "Genesis 1:1?x",
                "Genesis 1:1%0a",
                "Genesis 1:1\n",
            ]:
                self.assertIn("error", await server.read(bad, transport))
            store.assert_not_called()
            for code in (301, 401, 403, 429, 500, 200):
                payload = {"message": secret}
                result = await server.read("Genesis 1:1", transport)
                self.assertIn("error", result)
                self.assertNotIn(secret, str(result))
            self.assertEqual(
                seen,
                [("GET", "https://www.sefaria.org/api/v3/texts/Genesis_1:1", secret)]
                * 6,
            )
            payload = {"ref": "Genesis 1:1"}
            store.return_value = ("stored", "new-secret")
            self.assertEqual(await server.read("Genesis 1:1", transport), payload)
            self.assertEqual(seen[-1][-1], "new-secret")
            store.return_value = ("missing", None)
            self.assertIn(
                "agora_auth_setup", str(await server.read("Genesis 1:1", transport))
            )
            store.return_value = ("environment", "bad\r\nheader")
            self.assertIn("error", await server.read("Genesis 1:1", transport))
            self.assertEqual(len(seen), 7)

    async def test_semantic(self):
        seen = []

        def handler(req):
            seen.append(
                (
                    req.method,
                    str(req.url),
                    json.loads(req.content),
                    req.headers["x-api-key"],
                )
            )
            return httpx.Response(200, json={"results": [{"ref": "Genesis 1:1"}]})

        client = httpx.AsyncClient
        with (
            patch.object(
                server.credentials,
                "credential",
                return_value=("stored", "synthetic-secret"),
            ),
            patch.object(
                server.httpx,
                "AsyncClient",
                side_effect=lambda **kw: client(
                    **{**kw, "transport": httpx.MockTransport(handler)}
                ),
            ),
        ):
            result = await server.sefaria_semantic_search(" Sabbath ", 1)
            self.assertEqual(result["results"][0]["ref"], "Genesis 1:1")
            self.assertIn("error", await server.sefaria_semantic_search(" "))
            for limit in [0, 11, True]:
                with self.assertRaises(Exception):
                    await server.mcp.call_tool(
                        "sefaria_semantic_search",
                        {"query": "test", "result_limit": limit},
                    )
        self.assertEqual(
            seen,
            [
                (
                    "POST",
                    "https://www.sefaria.org/api/knn-search",
                    {"query": "Sabbath", "result_limit": 1, "include_text": False},
                    "synthetic-secret",
                )
            ],
        )

    async def test_escaped_echo(self):
        secret = r'synthetic-"key\value'
        with patch.object(
            server.credentials, "credential", return_value=("stored", secret)
        ):
            for data in [{"results": [{"text": "echo " + secret}]}, {secret: 1}]:
                transport = httpx.MockTransport(
                    lambda req: httpx.Response(200, json=data)
                )
                result = await server.read("Genesis 1:1", transport)
                self.assertEqual(result, {"error": "Unexpected API response"})
