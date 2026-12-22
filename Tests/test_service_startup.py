import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
with patch.dict(os.environ, {"SKIP_RAG_INIT": "1"}):
    import app as backend_app

class ServiceStartupTests(unittest.TestCase):
    def test_skip_then_initialize_once(self):
        with patch.object(backend_app, "_services_initialized", False):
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
