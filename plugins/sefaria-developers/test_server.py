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
