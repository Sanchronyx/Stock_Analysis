import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
with patch.dict(os.environ, {"SKIP_RAG_INIT": "1", "SECRET_KEY": secrets.token_hex(32)}):
    import app as backend_app

class ServiceStartupTests(unittest.TestCase):
    def test_skip_then_initialize_once(self):
        with patch.object(backend_app, "_services_initialized", False), patch.object(backend_app, "_recommend", None):
            with patch.object(backend_app, "initialize_services") as init:
                client = backend_app.app.test_client()
                with patch.dict(os.environ, {"SKIP_RAG_INIT": "1"}):
                    client.get("/__missing__")
                init.assert_not_called()
                with patch.dict(os.environ, {"SKIP_RAG_INIT": "0"}):
                    client.get("/__missing__")
                    client.get("/__missing__")
                init.assert_called_once_with()
                response = client.get("/api/health")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json()["status"], "healthy")
                init.assert_called_once_with()

    @patch.dict(os.environ, {"SKIP_RAG_INIT": "0"})
    @patch.object(backend_app, "_services_initialized", False)
    @patch.object(backend_app, "_recommend", None)
    def test_failed_agent_keeps_cache_and_backend_available(self):
        from config.settings import config
        with (
            patch.object(backend_app, "AI_AGENT_AVAILABLE", True),
            patch.object(config, "GEMINI_API_KEY", "dummy"),
            patch.object(backend_app, "initialize_agent_service", side_effect=RuntimeError),
            patch("routes.ai_analysis.get_stock_analysis_db") as db,
        ):
            client = backend_app.app.test_client()
            health = client.get("/api/health")
            self.assertEqual(health.status_code, 200)
            self.assertFalse(health.get_json()["ai_agent_available"])
            self.assertEqual(client.post("/api/regenerate/2330").status_code, 503)
            self.assertEqual(client.get("/api/taiwan-stock-prediction/2330").status_code, 503)
            db.assert_not_called()

    @unittest.skipUnless(backend_app.AI_AGENT_AVAILABLE, "requires requirements-ai.txt")
    @patch.dict(os.environ, {"SKIP_RAG_INIT": "0"})
    @patch.object(backend_app, "_services_initialized", False)
    @patch.object(backend_app, "_recommend", None)
    def test_recommendation_through_agent(self):
        from config.settings import config
        from ai_system.agent import agent_integration as integration
        with (
            patch.object(config, "GEMINI_API_KEY", "dummy"),
            patch.object(config, "GEMINI_MODEL", "offline-model"),
            patch.object(config, "USE_SEMANTIC_KERNEL", False, create=True),
            patch.object(integration, "_agent_integration_service", None),
            patch.object(integration.AgentIntegrationService, "_initialize_modular_rag"),
            patch("services.twse_api.get_twse_service") as market,
            patch("google.generativeai.configure"),
            patch("google.generativeai.GenerativeModel") as model,
        ):
            market.return_value.get_stock_price.return_value = {"closing_price": 100, "name": "Example"}
            generate = model.return_value.generate_content
            generate.return_value.text = "offline response"
            client = backend_app.app.test_client()
            response = client.get("/api/taiwan-stock-recommendation/2330")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.get_json()["recommendation"], "offline response")
            model.assert_called_once_with("offline-model")
            generate.assert_called_once()

            generate.side_effect = RuntimeError("402 billing disabled for private-project")
            response = client.get("/api/taiwan-stock-recommendation/2330")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.get_json()["error"], "provider_billing_limit")
            self.assertNotIn(b"private-project", response.data)

    @patch.dict(os.environ, {"SKIP_RAG_INIT": "1"})
    @patch("services.yu_cheng_prediction.get_yu_cheng_service")
    def test_combined_prediction_without_ai(self, service):
        service.return_value.get_prediction.return_value = {"available": True, "signal": "test"}
        client = backend_app.app.test_client()
        for prefix in ("", "/api/taiwan-stocks"):
            response = client.get(prefix + "/price-prediction/combined/2330")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.get_json()["ml_prediction"]["available"])
            self.assertFalse(response.get_json()["ai_prediction"]["available"])
        self.assertEqual(client.get("/price-prediction/ai/2330").status_code, 503)
        self.assertEqual(client.get("/api/discover-taiwan-stocks").status_code, 503)

    @patch.dict(os.environ, {"SKIP_RAG_INIT": "1"})
    @patch("services.stock_service.get_twse_service")
    def test_stock_sorting_and_invalid_pages(self, market):
        client = backend_app.app.test_client()
        for value in ("invalid", "0", "-1"):
            response = client.get("/api/stock-list", query_string={"page": value})
            self.assertEqual(response.status_code, 400)
        market.assert_not_called()
        market.return_value.get_all_stocks.return_value = [
            {"Code": "A", "ClosingPrice": 110, "Change": 10, "TradeVolume": "1.5M"},
            {"Code": "B", "ClosingPrice": "90", "Change": "-10", "TradeVolume": "12,000"},
            {"Code": "C", "ClosingPrice": "90", "Change": "90", "TradeVolume": "900K"},
        ]
        stocks = client.get("/api/stock-list?sort_by=volume&order=desc").get_json()["stocks"]
        self.assertEqual([s["stock_id"] for s in stocks], ["A", "C", "B"])
        self.assertEqual([s["price_change"] for s in stocks], ["+10.00%", "+0.00%", "-10.00%"])
        top = client.get("/api/top12").get_json()
        self.assertEqual([s["stock_id"] for s in top], ["A", "C", "B"])
