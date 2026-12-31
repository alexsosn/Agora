import os
import re
import time
import unittest
from unittest.mock import Mock, patch

import credentials as c
import httpx


class TestAuth(unittest.TestCase):
    def setUp(self):
        self.store = Mock()
        self.store.get_password.return_value = None
        self.enterContext(patch.object(c, "backend", return_value=self.store))
        self.enterContext(patch.dict(os.environ, SEFARIA_API_KEY=""))
        self.client = self.enterContext(httpx.Client(trust_env=False))

    def form(self, remove=False):
        self.url = c.start("sefaria", remove, launch=False)["url"]
        self.headers = {"Origin": self.url.rsplit("/", 1)[0]}
        page = self.client.get(self.url)
        # no-referrer can cause browsers to send Origin: null on POST.
        self.assertEqual(page.headers["Referrer-Policy"], "same-origin")
        self.data = {
            "csrf": re.search('name="csrf" value="([^"]+)', page.text)[1],
            "action": c._active.action,
            "key": "synthetic-secret",
        }

    def post(self):
        return self.client.post(self.url, data=self.data, headers=self.headers)

    def test_flow(self):
        self.form()
        self.assertEqual(
            self.client.get(self.url, headers={"Host": "evil.test"}).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                self.url, data=self.data, headers={"Origin": "https://example.org"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.url, data=dict(self.data, csrf="bad"), headers=self.headers
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                self.url, data=dict(self.data, key="bad"), headers=self.headers
            ).status_code,
            400,
        )
        self.store.set_password.assert_not_called()
        self.assertNotIn("synthetic-secret", self.post().text)
        time.sleep(0.05)
        with self.assertRaises(httpx.TransportError):
            self.post()
        self.store.set_password.assert_called_once_with(
            "Agora", "sefaria", "synthetic-secret"
        )
        self.store.get_password.return_value = "old-key1"
        self.form()
        self.assertEqual(self.data["action"], "replace")
        self.assertEqual(self.post().status_code, 200)
        self.form(True)
        self.data["action"] = "cancel"
        self.post()
        self.store.delete_password.assert_not_called()
        self.form(True)
        self.post()
        self.store.delete_password.assert_called_once_with("Agora", "sefaria")

    def test_expiry(self):
        url = c.start("sefaria", ttl=0.01, launch=False)["url"]
        time.sleep(0.4)
        with self.assertRaises(httpx.TransportError):
            self.client.get(url)

    def test_locked(self):
        self.store.get_password.side_effect = RuntimeError("sensitive")
        self.assertEqual(c.start("sefaria")["status"], "unavailable")

    def test_stale_confirmation(self):
        for before, remove in [(None, False), ("old-key1", False), ("old-key1", True)]:
            self.store.get_password.return_value = before
            self.form(remove)
            self.store.get_password.return_value = "different-key"
            self.assertEqual(self.post().status_code, 409)
        self.store.set_password.assert_not_called()
        self.store.delete_password.assert_not_called()
