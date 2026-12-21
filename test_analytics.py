"""Synthetic error reports and dashboard integration."""
import unittest
from io import BytesIO

from app import app
from error_analytics import summarize_errors


def entry(time, source="api[2]", message="down", level="ERROR"):
    return (f"2026-12-20T{time}Z", level, "lab01", source, message)


class AnalyticsTests(unittest.TestCase):
    def test_empty_and_non_errors(self):
        for rows in ([], [entry("08:00:00", level="WARNING")]):
            self.assertEqual(summarize_errors(rows), {
                "timeline": [], "peak": 0, "services": [], "repeats": []
            })

    def test_minute_boundary_pid_and_exact_messages(self):
        report = summarize_errors([
            entry("08:01:00"), entry("08:00:59", "api[1]"),
            entry("08:00:59", "worker", "Down"),
            entry("08:00:59", level="INFO"),
        ])
        self.assertEqual(report["timeline"], [
            ("2026-12-20T08:00", 2), ("2026-12-20T08:01", 1)
        ])
        self.assertEqual(report["peak"], 2)
        self.assertEqual(report["services"], [("api", 2), ("worker", 1)])
        self.assertEqual(report["repeats"], [("down", 2)])

    def test_top_five(self):
        rows = [entry("08:00:00", str(i)) for i in range(1, 7) for _ in range(i)]
        self.assertEqual(summarize_errors(rows)["services"],
                         [(str(i), i) for i in range(6, 1, -1)])

    def test_sample_and_upload(self):
        client = app.test_client()
        self.assertIn('data-service="backup-inventory"', client.get("/").text)
        data = b'2026-12-20T08:00:01Z ERROR lab01 api[2]: <oops>\n' * 2
        response = client.post("/", data={"file": (BytesIO(data), "demo.log")})
        self.assertIn('data-minute="2026-12-20T08:00" data-count="2"', response.text)
        self.assertIn('data-service="api"', response.text)
        self.assertIn('2×</b> &lt;oops&gt;', response.text)
        data = data.replace(b"ERROR", b"INFO")
        response = client.post("/", data={"file": (BytesIO(data), "demo.log")})
        self.assertIn("No errors recorded", response.text)
