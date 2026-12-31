import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import django
import httpx
import jsonschema
from django.db import connection, connections
from django.test import Client, override_settings
from django.utils import timezone

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ledger.settings")
django.setup()
from ledger.models import CatalogSearch, PublicBudget, Quote, RequestBudget  # noqa: E402
from ledger.pricing import COOLDOWN, MODELS, TTL, cached_quote, normalize  # noqa: E402

# Repository root natively; "/" in the backend-test image, which copies both folders there.
ROOT = Path(__file__).resolve().parents[2]
FIXTURE = json.loads((ROOT / "mock/snapshots/deepseek-v3.2.json").read_text())
MODEL = FIXTURE["model"]["id"]


def command(*args, schema="ledger_tests"):
    env = {**os.environ, "RELEASE_SCHEMA": schema}
    return subprocess.run(
        [sys.executable, *args], env=env, check=True, capture_output=True, text=True
    )


class NormalizeTests(unittest.TestCase):
    def test_free_offer_preserved(self):
        payload = deepcopy(FIXTURE)
        payload["cheapest"]["input_per_1M"] = 0
        self.assertEqual(normalize(payload, MODEL)["input"], 0)

    def test_invalid_offer_rejected(self):
        for key, value in [
            ("input_per_1M", -1),
            ("output_per_1M", True),
            ("cache_read_per_1M", -1),
            ("cache_read_per_1M", True),
            ("currency", "EUR"),
        ]:
            payload = deepcopy(FIXTURE)
            payload["cheapest"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                normalize(payload, MODEL)

    def test_optional_cache_rate(self):
        payload = deepcopy(FIXTURE)
        del payload["cheapest"]["cache_read_per_1M"]
        self.assertIsNone(normalize(payload, MODEL)["cache_read"])
        for rate in [None, 0, 0.13]:
            payload["cheapest"]["cache_read_per_1M"] = rate
            self.assertEqual(normalize(payload, MODEL)["cache_read"], rate)


class StackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        command("migrate.py")

    def setUp(self):
        PublicBudget.objects.all().delete()
        RequestBudget.objects.all().delete()
        CatalogSearch.objects.all().delete()
        Quote.objects.all().delete()
        from shared.history import _seeded, _seen
        from shared.models import PricePoint, SharedComparison

        SharedComparison.objects.using("shared").all().delete()
        PricePoint.objects.using("shared").all().delete()
        _seen.clear()
        _seeded.clear()

    def test_shared_comparison_lifecycle(self):
        from datetime import timedelta

        client = Client()
        payload = {
            "models": ["model/a"],
            "workload": {
                "input": "2000",
                "output": "500",
                "requests": "1000",
                "cachedPercent": "50",
            },
            "selected": "model/a",
        }
        response = client.post(
            "/api/comparisons", data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 201)
        link = response.json()
        self.assertRegex(link["id"], r"^[A-Za-z0-9_-]{22}$")
        read = client.get("/api/comparisons/" + link["id"])
        self.assertEqual(read.status_code, 200)
        self.assertEqual({k: read.json()[k] for k in payload}, payload)
        self.assertEqual(client.get(link["url"]).status_code, 200)
        self.assertTrue(client.get(link["url"]).headers["Content-Type"].startswith("text/html"))
        self.assertEqual(client.get("/api/comparisons").status_code, 405)
        self.assertEqual(client.post("/api/comparisons/" + link["id"]).status_code, 405)
        other = client.post(
            "/api/comparisons", data=json.dumps(payload), content_type="application/json"
        ).json()["id"]
        with patch("shared.links.timezone.now", return_value=timezone.now() + timedelta(days=31)):
            self.assertEqual(client.get("/api/comparisons/" + link["id"]).status_code, 410)
            self.assertEqual(client.get("/api/comparisons/" + link["id"]).status_code, 404)
            self.assertEqual(
                client.post(
                    "/api/comparisons", data=json.dumps(payload), content_type="application/json"
                ).status_code,
                201,
            )
            self.assertEqual(client.get("/api/comparisons/" + other).status_code, 404)

    def test_comparison_validation(self):
        client = Client()
        payload = {
            "models": ["a"],
            "workload": {"input": "1", "output": "1", "requests": "1", "cachedPercent": "0"},
            "selected": "a",
        }
        for change in (
            {"models": [str(n) for n in range(21)]},
            {"models": [1]},
            {"models": ["a", "a"]},
            {"workload": {"input": "1"}},
            {"selected": "b"},
        ):
            with self.subTest(change=change):
                self.assertEqual(
                    client.post(
                        "/api/comparisons",
                        data=json.dumps({**payload, **change}),
                        content_type="application/json",
                    ).status_code,
                    400,
                )
        self.assertEqual(
            client.post(
                "/api/comparisons", data="x" * 4097, content_type="application/json"
            ).status_code,
            413,
        )
        self.assertEqual(
            client.post("/api/comparisons", data="x", content_type="text/plain").status_code, 415
        )
        self.assertEqual(
            client.post("/api/comparisons", data="{", content_type="application/json").status_code,
            400,
        )

    def test_first_history_read_fetches_quote_and_history_once(self):
        client = Client()
        with patch("ledger.provider.httpx.get", wraps=httpx.get) as fetch:
            first = client.get("/api/v1/prices/history", {"model": MODEL})
            self.assertEqual(first.status_code, 200)
            model = first.json()["models"][0]
            self.assertGreater(len(model["points"]), 1)
            self.assertIsNotNone(model["change"])
            again = client.get("/api/v1/prices/history", {"model": MODEL})
            self.assertEqual(again.json(), first.json())
            self.assertEqual(fetch.call_count, 2)

    def test_first_mcp_history_read_needs_no_price_call(self):
        response = Client().post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "get_price_history", "arguments": {"model": MODEL}},
            },
            content_type="application/json",
        )
        result = response.json()["result"]
        self.assertFalse(result["isError"], result)
        data = json.loads(result["content"][0]["text"])
        self.assertGreater(len(data["models"][0]["points"]), 1)

    def test_history_keeps_recorded_points_when_quote_budget_is_exhausted(self):
        from datetime import timedelta

        from shared.models import PricePoint

        yesterday = timezone.now().date() - timedelta(days=1)
        PricePoint.objects.using("shared").create(
            model_id=MODEL, day=yesterday, provider="fixture", input=1, output=2
        )
        RequestBudget.objects.create(pk=1, recent=[timezone.now().timestamp()] * 16)
        with patch("ledger.provider.httpx.get") as fetch:
            response = Client().get("/api/v1/prices/history", {"model": MODEL})
            fetch.assert_not_called()
        self.assertEqual(response.status_code, 200)
        points = response.json()["models"][0]["points"]
        self.assertEqual([point["day"] for point in points], [yesterday.isoformat()])

    def test_daily_history_and_seed(self):
        from datetime import timedelta

        from shared.models import PricePoint

        cached_quote(MODEL)
        cached_quote(MODEL)
        points = PricePoint.objects.using("shared").filter(model_id=MODEL)
        self.assertEqual(points.count(), 1)
        today = timezone.now()
        with patch("shared.history.timezone.now", return_value=today + timedelta(days=1)):
            cached_quote(MODEL)
        self.assertEqual(points.count(), 2)
        points.all().delete()
        from shared.history import _seen

        _seen.clear()
        cached_quote(MODEL)
        with patch(
            "shared.history.provider_get",
            wraps=__import__("shared.history", fromlist=["provider_get"]).provider_get,
        ) as fetch:
            Client().get("/api/v1/prices/history", {"model": MODEL})
            Client().get("/api/v1/prices/history", {"model": MODEL})
            self.assertEqual(fetch.call_count, 1)
        self.assertGreater(points.count(), 1)

    def test_shared_database_failure_does_not_break_quotes(self):
        from django.db import DatabaseError

        with patch("shared.history.PricePoint.objects.using", side_effect=DatabaseError("offline")):
            self.assertEqual(Client().get("/api/prices", {"model": MODEL}).status_code, 200)

    def test_alb_private_host_health(self):
        client = Client(HTTP_HOST="10.40.10.8:8000")
        self.assertEqual(client.get("/healthz").status_code, 200)
        self.assertEqual(client.get("/api/prices").status_code, 400)

    def test_public_and_mcp_contract(self):
        client = Client()

        def rpc(method, params=None):
            return client.post(
                "/mcp",
                {"jsonrpc": "2.0", "id": 3, "method": method, "params": params or {}},
                content_type="application/json",
                headers={
                    "MCP-Protocol-Version": "2025-11-25",
                    "Accept": "application/json, text/event-stream",
                },
            )

        discovery = client.get("/api/v1").json()
        self.assertEqual(discovery["mcp"], "/mcp")
        for page in (
            discovery["docs"],
            "/docs/mcp.html",
            "/docs/swagger.html",
            discovery["openapi"],
        ):
            self.assertEqual(client.get(page).status_code, 200, page)
        self.assertEqual(client.get("/docs").headers["Location"], "docs/")
        self.assertEqual(
            rpc(
                "initialize",
                {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "ci", "version": "1"},
                },
            ).json()["result"]["protocolVersion"],
            "2025-11-25",
        )
        legacy = client.post(
            "/mcp",
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"},
            },
            content_type="application/json",
        )
        self.assertEqual(legacy.status_code, 200)
        self.assertEqual(legacy.json()["result"]["protocolVersion"], "2025-11-25")
        obsolete = client.post(
            "/mcp",
            {"jsonrpc": "2.0", "id": 5, "method": "ping"},
            content_type="application/json",
            headers={"MCP-Protocol-Version": "2025-03-26"},
        )
        self.assertEqual(obsolete.status_code, 400)
        self.assertEqual(obsolete.json()["error"]["code"], -32600)
        self.assertEqual(
            client.post(
                "/mcp",
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                content_type="application/json",
            ).status_code,
            202,
        )
        tools = rpc("tools/list").json()["result"]["tools"]
        self.assertEqual(
            {t["name"] for t in tools}, {"search_models", "get_prices", "get_price_history"}
        )
        for endpoint, name, args in [
            (discovery["models"], "search_models", {"search": "gpt-oss"}),
            (discovery["prices"], "get_prices", {"model": MODEL}),
            (discovery["history"], "get_price_history", {"model": MODEL}),
        ]:
            expected = client.get(endpoint, args)
            self.assertEqual(expected.status_code, 200)
            self.assertEqual(expected.headers["Access-Control-Allow-Origin"], "*")
            output = rpc("tools/call", {"name": name, "arguments": args}).json()["result"]
            self.assertFalse(output["isError"])
            self.assertEqual(json.loads(output["content"][0]["text"]), expected.json())
        self.assertTrue(
            rpc("tools/call", {"name": "get_prices", "arguments": {"model": "unknown"}}).json()[
                "result"
            ]["isError"]
        )
        self.assertEqual(
            rpc("tools/call", {"name": "get_prices", "arguments": {"model": ["bad"]}}).json()[
                "error"
            ]["code"],
            -32602,
        )
        self.assertEqual(
            client.get("/mcp", headers={"Origin": "https://unrelated.invalid"}).status_code, 403
        )
        self.assertEqual(client.get("/mcp").status_code, 405)
        self.assertEqual(
            client.post("/mcp", "x" * 16385, content_type="application/json").status_code, 413
        )

    @override_settings(USAGE_URL="https://usage.invalid/v1/usage")
    def test_public_calls_are_counted_without_robots(self):
        from ledger.usage import sender

        def call(agent, **headers):
            client = Client(headers={"User-Agent": agent, **headers})
            client.get("/api/v1")  # discovery
            client.get("/api/prices", {"model": MODEL})  # the web app
            client.get("/api/v1/prices", {"model": "unknown"})  # not answered
            client.get("/api/v1/prices", {"model": MODEL})
            client.post(
                "/mcp",
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": "get_prices", "arguments": {"model": MODEL}},
                },
                content_type="application/json",
            )

        with patch("ledger.usage.httpx.post") as post:
            call("mcp-observatory-probe/1.0")
            call("Mozilla/5.0 (Windows NT 10.0) Chrome/150")  # scanner posing as a browser
            call("python-httpx/0.28")
            call("Mozilla/5.0 Chrome/150", **{"Sec-Fetch-Site": "cross-site"})
            sender.submit(lambda: None).result()
        sent = [c.kwargs["json"] for c in post.call_args_list]
        self.assertEqual([e["code"] for e in sent], ["api", "mcp", "api", "mcp"])
        self.assertEqual(set(sent[0]), {"project", "event", "version", "os", "code", "label"})

    @override_settings(PUBLIC_PEER_PER_MINUTE=2, PUBLIC_TOTAL_PER_MINUTE=3, PUBLIC_TOTAL_PER_DAY=4)
    def test_shared_public_limits(self):
        client = Client()
        with patch("ledger.limits.time.time", return_value=86400):
            self.assertEqual(client.get("/api/v1").status_code, 200)
            self.assertEqual(client.get("/mcp").status_code, 405)
            blocked = client.get("/api/models", HTTP_X_FORWARDED_FOR="198.51.100.1")
            self.assertEqual((blocked.status_code, blocked.headers["Retry-After"]), (429, "60"))
            self.assertEqual(client.get("/api/v1", REMOTE_ADDR="192.0.2.2").status_code, 200)
            self.assertEqual(client.get("/api/v1", REMOTE_ADDR="192.0.2.3").status_code, 429)
            self.assertEqual(client.get("/healthz").status_code, 200)
        with patch("ledger.limits.time.time", return_value=86460):
            self.assertEqual(client.get("/api/v1").status_code, 200)
            self.assertEqual(client.get("/api/v1").headers["Retry-After"], "86340")
        with patch("ledger.limits.time.time", return_value=172800):
            self.assertEqual(client.get("/api/v1").status_code, 200)

    def test_contracts_and_http_cache(self):
        from django.conf import settings

        schema = json.loads((ROOT / "contracts/quote.json").read_text())
        for model in MODELS:
            response = httpx.get(
                f"{settings.PROVIDER_BASE}/cheapest", params={"model": model, "limit": 1}
            )
            response.raise_for_status()
            jsonschema.validate(response.json(), schema)
            self.assertEqual(response.json()["model"]["id"], model)
        response = Client().get("/api/prices")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        jsonschema.validate(data, json.loads((ROOT / "contracts/prices.json").read_text()))
        self.assertEqual(
            (len(data["offers"]), data["source"], data["unavailable"]), (3, "fixture", 0)
        )
        with patch("ledger.pricing.httpx.get") as fetch:
            self.assertEqual(Client().get("/api/prices").json(), data)
            fetch.assert_not_called()

    def test_concurrent_cold_reads_share_fetch(self):
        def read(_):
            try:
                return cached_quote(MODEL)["id"]
            finally:
                connections.close_all()

        with (
            patch("ledger.pricing.httpx.get", wraps=httpx.get) as fetch,
            ThreadPoolExecutor(4) as pool,
        ):
            self.assertEqual(list(pool.map(read, range(4))), [MODEL] * 4)
            self.assertEqual(fetch.call_count, 1)

    def test_budget_still_allows_warm_starter_quotes(self):
        model = list(MODELS)[-1]
        cached_quote(model)
        RequestBudget.objects.update(recent=[timezone.now().timestamp()] * 16)
        with patch("ledger.pricing.httpx.get") as fetch:
            response = Client().get("/api/prices")
            self.assertEqual(response.status_code, 200)
            self.assertEqual([offer["id"] for offer in response.json()["offers"]], [model])
            self.assertEqual(response.json()["unavailable"], 2)
            fetch.assert_not_called()

    def test_search_caches_results_and_fetches_only_the_added_model(self):
        client = Client()
        with patch("ledger.provider.httpx.get", wraps=httpx.get) as fetch:
            data = client.get("/api/models", {"search": "gpt-oss-20b"}).json()
            self.assertEqual(data["count"], 1)
            model = data["models"][0]["id"]
            self.assertEqual(fetch.call_count, 1)
            self.assertFalse(Quote.objects.exists())
            self.assertEqual(client.get("/api/models", {"search": "GPT-OSS-20B"}).json(), data)
            self.assertEqual(client.get("/api/prices", {"model": "unknown"}).status_code, 404)
            for _ in range(2):
                response = client.get("/api/prices", {"model": model})
                self.assertEqual(response.json()["offers"][0]["id"], model)
            self.assertEqual(fetch.call_count, 3)

    def test_first_call_prices_unsearched_catalog_model(self):
        model = "openai/gpt-oss-20b"
        client = Client()
        with patch("ledger.provider.httpx.get", wraps=httpx.get) as fetch:
            response = client.get("/api/v1/prices", {"model": model})
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.json()["offers"][0]["id"], model)
            self.assertEqual(fetch.call_count, 2)

    def test_first_call_history_and_mcp_resolve_unsearched_model(self):
        model = "openai/gpt-oss-20b"
        client = Client()
        for endpoint in ("/api/prices/history", "/api/v1/prices/history"):
            with self.subTest(endpoint=endpoint):
                CatalogSearch.objects.all().delete()
                response = client.get(endpoint, {"model": model})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["models"][0]["id"], model)
        for tool in ("get_prices", "get_price_history"):
            with self.subTest(tool=tool):
                CatalogSearch.objects.all().delete()
                response = client.post(
                    "/mcp",
                    {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": tool, "arguments": {"model": model}},
                    },
                    content_type="application/json",
                )
                result = response.json()["result"]
                self.assertFalse(result["isError"], result)
                data = json.loads(result["content"][0]["text"])
                self.assertEqual(
                    data["offers" if tool == "get_prices" else "models"][0]["id"], model
                )

    def test_first_call_exact_match_and_truncated_catalog(self):
        model = "openai/gpt-oss-20b"
        CatalogSearch.objects.create(
            term="",
            result={
                "count": 100,
                "models": [{"id": f"other/model-{n}", "name": "Other"} for n in range(50)],
                "stale": False,
            },
            refresh_after=timezone.now() + TTL,
        )
        client = Client()
        self.assertEqual(client.get("/api/prices", {"model": model}).status_code, 200)
        # A substring is not an exact catalog ID even when search finds a real model.
        self.assertEqual(client.get("/api/prices", {"model": "gpt-oss-20b"}).status_code, 404)
        self.assertEqual(
            client.get("/api/v1/prices/history", {"model": "no-such-model"}).status_code, 404
        )

    def test_long_unknown_model_ids_return_404(self):
        client = Client(raise_request_exception=False)
        for model in ("x" * 150, "ß" * 100):
            for endpoint in ("/api/v1/prices", "/api/v1/prices/history"):
                with self.subTest(model=model, endpoint=endpoint):
                    response = client.get(endpoint, {"model": model})
                    self.assertEqual(response.status_code, 404, response.content)
                    self.assertEqual(response.json(), {"error": "Choose a model from the catalog."})

    def test_long_id_search_requires_full_exact_match(self):
        model = "x" * 150
        CatalogSearch.objects.create(
            term=model[:100],
            result={"count": 1, "models": [{"id": model[:100], "name": "Prefix"}], "stale": False},
            refresh_after=timezone.now() + TTL,
        )
        client = Client(raise_request_exception=False)
        for endpoint in ("/api/v1/prices", "/api/v1/prices/history"):
            with self.subTest(endpoint=endpoint):
                response = client.get(endpoint, {"model": model})
                self.assertEqual(response.status_code, 404, response.content)

    def test_incomplete_or_stale_search_miss_is_not_a_404(self):
        client = Client()
        for result in (
            {"count": 51, "models": [], "stale": False},
            {"count": 0, "models": [], "stale": True},
        ):
            with (
                self.subTest(result=result),
                patch("ledger.reads.search_catalog", return_value=result),
            ):
                self.assertEqual(
                    client.get("/api/v1/prices", {"model": "missing"}).status_code, 503
                )
                self.assertEqual(
                    client.get("/api/v1/prices/history", {"model": "missing"}).status_code, 503
                )

    def test_unsearched_lookup_respects_budget_and_catalog_outage(self):
        model = "openai/gpt-oss-20b"
        client = Client()
        RequestBudget.objects.create(pk=1, recent=[timezone.now().timestamp()] * 16)
        with patch("ledger.provider.httpx.get") as fetch:
            self.assertEqual(client.get("/api/v1/prices", {"model": model}).status_code, 429)
            fetch.assert_not_called()
        RequestBudget.objects.all().delete()
        with patch("ledger.provider.httpx.get", side_effect=httpx.ConnectError("offline")):
            self.assertEqual(client.get("/api/v1/prices", {"model": model}).status_code, 503)

    def test_budget_is_shared_by_search_and_quote(self):
        RequestBudget.objects.create(pk=1, recent=[timezone.now().timestamp()] * 16)
        with patch("ledger.provider.httpx.get") as fetch:
            self.assertEqual(Client().get("/api/models").status_code, 429)
            self.assertEqual(Client().get("/api/prices", {"model": MODEL}).status_code, 429)
            fetch.assert_not_called()

    def test_outage_and_cooldown(self):
        warm = cached_quote(MODEL)
        Quote.objects.update(fetched_at=timezone.now() - TTL)
        with patch("ledger.pricing.httpx.get", side_effect=httpx.ConnectError("offline")) as fetch:
            first = Client().get("/api/prices").json()
            self.assertTrue(first["offers"][0]["stale"])
            self.assertEqual(first["offers"][0]["input"], warm["input"])
            self.assertEqual(first["unavailable"], 2)
            self.assertEqual(Client().get("/api/prices").json(), first)
            self.assertEqual(fetch.call_count, 3)
            Quote.objects.all().delete()
            self.assertEqual(Client().get("/api/prices").status_code, 503)
        Quote.objects.update(retry_after=timezone.now() - COOLDOWN)
        self.assertEqual(Client().get("/api/prices").status_code, 200)

    def test_migrations_and_release_rollback(self):
        warm = cached_quote(MODEL)
        candidate = "ledger_candidate"
        command("migrate.py", schema=candidate)
        # Rehearse reverse and forward in candidate while the old schema stays readable.
        command("manage.py", "migrate", "ledger", "zero", "--noinput", schema=candidate)
        with connection.cursor() as cursor:
            cursor.execute("SELECT to_regclass('ledger_candidate.ledger_quote')")
            self.assertIsNone(cursor.fetchone()[0])
        command("migrate.py", schema=candidate)
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM ledger_candidate.ledger_quote")
            self.assertEqual(cursor.fetchone()[0], 0)
        with patch("ledger.pricing.httpx.get") as fetch:
            self.assertEqual(cached_quote(MODEL), warm)
            fetch.assert_not_called()

    def test_sibling_migrations_with_same_name_and_different_columns(self):
        # Simulate two real Django migration modules from diverging branches.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "fork_settings.py").write_text(
                "from ledger.settings import *\n"
                "import os\nMIGRATION_MODULES={'ledger':os.environ['FORK_MODULE']}\n"
            )
            for branch in ["alpha", "beta"]:
                module = root / branch
                module.mkdir()
                (module / "__init__.py").touch()
                (module / "0001_initial.py").write_text(
                    Path("ledger/migrations/0001_initial.py").read_text()
                )
                (module / "0002_branch.py").write_text(
                    "from django.db import migrations, models\n"
                    "class Migration(migrations.Migration):\n"
                    "    dependencies=[('ledger','0001_initial')]\n"
                    f"    operations=[migrations.AddField('quote','{branch}',"
                    "models.IntegerField(null=True))]\n"
                )
                env = {
                    **os.environ,
                    "PYTHONPATH": folder,
                    "DJANGO_SETTINGS_MODULE": "fork_settings",
                    "FORK_MODULE": branch,
                    "RELEASE_SCHEMA": f"ledger_{branch}",
                }
                subprocess.run(
                    [sys.executable, "migrate.py"], env=env, check=True, capture_output=True
                )
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT table_schema,column_name FROM information_schema.columns "
                    "WHERE table_name='ledger_quote' AND table_schema IN ('ledger_alpha','ledger_beta') "
                    "AND column_name IN ('alpha','beta') ORDER BY table_schema"
                )
                self.assertEqual(
                    cursor.fetchall(), [("ledger_alpha", "alpha"), ("ledger_beta", "beta")]
                )
