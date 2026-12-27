import json
import os
import sys
import tempfile
import unittest

# Ensure api/ is importable
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_DIR = os.path.join(ROOT_DIR, "api")
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

import app as api_module  # noqa: E402


class TestHousePriceAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_log_path = api_module.LOG_FILE_PATH
        cls._orig_max_file_lines = api_module.MAX_LOG_FILE_LINES
        cls._orig_api_key = os.environ.get("API_KEY")
        cls._temp_dir = tempfile.TemporaryDirectory()
        api_module.LOG_FILE_PATH = os.path.join(cls._temp_dir.name, "test_logs.jsonl")
        api_module.prediction_logs.clear()
        api_module._log_line_count = 0
        os.environ.pop("API_KEY", None)
        cls.client = api_module.app.test_client()

    @classmethod
    def tearDownClass(cls):
        api_module.LOG_FILE_PATH = cls._orig_log_path
        api_module.MAX_LOG_FILE_LINES = cls._orig_max_file_lines
        if cls._orig_api_key is None:
            os.environ.pop("API_KEY", None)
        else:
            os.environ["API_KEY"] = cls._orig_api_key
        cls._temp_dir.cleanup()

    def test_health_endpoint(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)

    def test_predict_valid(self):
        payload = {"LB": 100, "LT": 120, "KT": 3, "KM": 2, "GRS": 1}
        resp = self.client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "success")
        self.assertGreater(data["prediction"], 0)
        self.assertIn("model_used", data)

    def test_predict_exact_integer_float_accepted(self):
        payload = {"LB": 100.0, "LT": 120.0, "KT": 3.0, "KM": 2.0, "GRS": 1.0}
        resp = self.client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 200)

    def test_predict_fractional_float_rejected(self):
        payload = {"LB": 100.9, "LT": 120, "KT": 3, "KM": 2, "GRS": 1}
        resp = self.client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 400)

    def test_predict_out_of_range(self):
        payload = {"LB": -10, "LT": 120, "KT": 3, "KM": 2, "GRS": 1}
        resp = self.client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Validation Error", resp.get_json()["message"])

    def test_predict_invalid_type(self):
        payload = {"LB": "abc", "LT": 120, "KT": 3, "KM": 2, "GRS": 1}
        resp = self.client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 400)

    def test_predict_boolean_rejected(self):
        payload = {"LB": True, "LT": 120, "KT": 3, "KM": 2, "GRS": 1}
        resp = self.client.post("/predict", json=payload)
        self.assertEqual(resp.status_code, 400)

    def test_predict_missing_fields(self):
        resp = self.client.post("/predict", json={"LB": 100})
        self.assertEqual(resp.status_code, 400)

    def test_predict_invalid_json(self):
        resp = self.client.post("/predict", data="not-json", content_type="application/json")
        self.assertEqual(resp.status_code, 400)

    def test_metrics_logs_drift_endpoints(self):
        self.assertEqual(self.client.get("/metrics").status_code, 200)
        self.assertEqual(self.client.get("/logs").status_code, 200)
        self.assertEqual(self.client.get("/drift").status_code, 200)

    def test_api_key_protection_when_configured(self):
        os.environ["API_KEY"] = "secret-test-key"
        try:
            for path in ("/metrics", "/logs", "/drift"):
                self.assertEqual(self.client.get(path).status_code, 401)
                self.assertEqual(
                    self.client.get(path, headers={"X-API-Key": "wrong"}).status_code,
                    401,
                )
                self.assertEqual(
                    self.client.get(
                        path, headers={"X-API-Key": "secret-test-key"}
                    ).status_code,
                    200,
                )
        finally:
            os.environ.pop("API_KEY", None)

    def test_log_file_rotation(self):
        old_max = api_module.MAX_LOG_FILE_LINES
        api_module.MAX_LOG_FILE_LINES = 5
        try:
            for i in range(8):
                api_module.log_prediction(
                    {"LB": 100 + i, "LT": 120, "KT": 3, "KM": 2, "GRS": 1},
                    2_500_000_000.0,
                    "success",
                    model_used="test",
                )
            with open(api_module.LOG_FILE_PATH, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip()]
            self.assertLessEqual(len(lines), api_module.MAX_LOG_SIZE)
            for line in lines:
                parsed = json.loads(line)
                self.assertIn("timestamp", parsed)
        finally:
            api_module.MAX_LOG_FILE_LINES = old_max


if __name__ == "__main__":
    unittest.main()
