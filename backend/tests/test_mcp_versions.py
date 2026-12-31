import json
import os
import unittest

import django
from django.test import RequestFactory
from django.urls import resolve

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()


class MCPVersionTests(unittest.TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.view = resolve("/mcp").func

    def rpc(self, message, version=None):
        headers = {"Accept": "application/json, text/event-stream"}
        if version is not None:
            headers["MCP-Protocol-Version"] = version
        request = self.factory.post(
            "/mcp", json.dumps(message), content_type="application/json", headers=headers
        )
        response = self.view(request)
        return response.status_code, json.loads(response.content)

    def test_initialization_negotiates_only_supported_versions(self):
        for requested, selected in (
            ("2025-03-26", "2025-11-25"),
            ("2025-06-18", "2025-06-18"),
            ("2025-11-25", "2025-11-25"),
        ):
            with self.subTest(requested=requested):
                status, result = self.rpc(
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "initialize",
                        "params": {"protocolVersion": requested},
                    }
                )
                self.assertEqual(status, 200)
                self.assertEqual(result["result"]["protocolVersion"], selected)
                status, result = self.rpc(
                    {"jsonrpc": "2.0", "id": 2, "method": "ping"}, version=selected
                )
                self.assertEqual((status, result["result"]), (200, {}))

    def test_obsolete_header_is_rejected(self):
        status, result = self.rpc(
            {"jsonrpc": "2.0", "id": 1, "method": "ping"}, version="2025-03-26"
        )
        self.assertEqual((status, result["error"]["code"]), (400, -32600))

    def test_modern_protocol_does_not_accept_batches(self):
        for version in ("2025-06-18", "2025-11-25"):
            with self.subTest(version=version):
                status, result = self.rpc(
                    [{"jsonrpc": "2.0", "id": 1, "method": "ping"}], version=version
                )
                self.assertEqual((status, result["error"]["code"]), (400, -32600))
