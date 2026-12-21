"""Exercise the local API with Flask's test client and synthetic data."""
import unittest
from io import BytesIO
from unittest.mock import patch

from app import MAX_FILE_SIZE, app

ENTRY = b"2026-12-20T10:03:02Z ERROR lab02 worker[42]: task failed\n"


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def check(self, response, status=200):
        self.assertEqual(response.status_code, status)
        self.assertTrue(response.is_json)
        body = response.get_json()
        self.assertEqual(set(body), {"data", "error"})
        if status == 200:
            self.assertIsNone(body["error"])
            self.assertIsInstance(body["data"], dict)
        else:
            self.assertIsNone(body["data"])
            self.assertIsInstance(body["error"], str)
            self.assertTrue(body["error"])
        return body["data"]

    def upload(self, content, name="demo.log"):
        response = self.client.post("/api/analyze", data={"file": (BytesIO(content), name)})
        response.request.input_stream.close()
        return response

    def test_health_and_summary(self):
        self.assertEqual(self.check(self.client.get("/api/health")), {"status": "ok"})
        data = self.check(self.client.get("/api/summary"))
        self.assertEqual(set(data), {"counts", "total", "skipped", "analytics"})
        self.assertEqual(data["counts"], {"INFO": 17, "ERROR": 3, "WARNING": 4, "DEBUG": 6})
        self.assertEqual((data["total"], data["skipped"]), (30, 0))
        self.assertEqual(data["analytics"]["peak"], 2)

    def test_logs(self):
        data = self.check(self.client.get("/api/logs"))
        self.assertEqual(data["count"], len(data["logs"]))
        self.assertEqual(data["count"], 30)
        self.assertEqual(set(data["logs"][0]), {"timestamp", "severity", "host", "source", "message"})
        errors = self.check(self.client.get("/api/logs?level=error"))
        self.assertEqual(errors["count"], 3)
        self.assertTrue(all(row["severity"] == "ERROR" for row in errors["logs"]))

    def test_search_and_combined_filters(self):
        for term in ("08:00:08Z", "2026-12-20 08:00:08", "ERROR", "LAB01",
                     "inventory-API[856]", "REFUSED"):
            with self.subTest(term=term):
                result = self.check(self.client.get("/api/logs", query_string={"search": term}))
                self.assertIn("2026-12-20T08:00:08Z", [row["timestamp"] for row in result["logs"]])
        result = self.check(self.client.get("/api/logs?level=ERROR&search=PoStGrEsQl"))
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["logs"][0]["source"], "inventory-api[856]")
        empty = self.check(self.client.get("/api/logs?level=INFO&search=permission%20denied"))
        self.assertEqual(empty, {"count": 0, "logs": []})

    def test_bad_parameters(self):
        for query in ("level=TRACE", "level=", "search=%20", "limit=5",
                      "level=INFO&level=ERROR", "search=a&search=b"):
            with self.subTest(query=query):
                self.check(self.client.get("/api/logs?" + query), 400)
        self.check(self.client.get("/api/summary?level=INFO"), 400)

    def test_upload_and_sample_isolation(self):
        response = self.upload(b"\xef\xbb\xbf" + ENTRY * 2 + b"broken\n", "demo.TXT")
        self.assertTrue(response.cache_control.no_store)
        data = self.check(response)
        self.assertEqual((data["total"], data["skipped"]), (2, 1))
        self.assertEqual(data["counts"]["ERROR"], 2)
        self.assertEqual(data["analytics"], {
            "peak": 2, "timeline": [["2026-12-20T10:03", 2]],
            "services": [["worker", 2]], "repeats": [["task failed", 2]]
        })
        self.assertEqual(self.check(self.client.get("/api/summary"))["total"], 30)

    def test_bad_uploads(self):
        for name, content in [("../x.log", ENTRY), ("x.csv", ENTRY), ("x.log", b""),
                              ("x.txt", b"invalid"), ("x.log", ENTRY + b"\xff"),
                              ("x.log", ENTRY + b"\x00")]:
            with self.subTest(name=name, size=len(content)):
                self.check(self.upload(content, name), 400)
        self.check(self.client.post("/api/analyze", json={}), 415)
        self.check(self.client.post("/api/analyze", content_type="multipart/form-data"), 400)
        files = [(BytesIO(ENTRY), name) for name in ("a.log", "b.log")]
        self.check(self.client.post("/api/analyze", data={"file": files}), 400)

    def test_size_limits(self):
        data = ENTRY.ljust(MAX_FILE_SIZE)
        self.check(self.upload(data))
        for extra in (1, 65537):
            self.check(self.upload(data + b"x" * extra), 413)

    def test_http_errors(self):
        self.check(self.client.get("/api/unknown"), 404)
        response = self.client.get("/api/analyze")
        self.check(response, 405)
        self.assertIn("POST", response.allow)
        with patch("app.analyze_logs", side_effect=OSError):
            self.check(self.client.get("/api/summary"), 500)
