"""Server-rendered controls and initial severity selection."""
from io import BytesIO
import unittest

from app import app


class DashboardTests(unittest.TestCase):
    def test_sample_filter(self):
        client = app.test_client()
        html = client.get("/?level=ERROR").text
        self.assertIn('data-level="ERROR" aria-pressed="true"', html)
        self.assertIn('id="visible-count">3</span> of 30 visible', html)
        self.assertEqual(html.count("<tr data-level="), 30)
        self.assertEqual(html.count('<tr data-level="ERROR">'), 3)
        self.assertEqual(html.count('<tr data-level="INFO" hidden>'), 17)
        with client.get("/static/script.js") as response:
            self.assertEqual(response.status_code, 200)

    def test_controls_for_both_sources(self):
        client = app.test_client()
        log = BytesIO(b'2026-12-20T08:00:01Z INFO demo app: <test>\n')
        upload = client.post("/", data={"file": (log, "demo.log")})
        self.assertIn("&lt;test&gt;", upload.text)
        for response in (client.get("/"), upload):
            self.assertEqual(response.status_code, 200)
            self.assertIn('data-timestamp="2026-12-20T08:00:01Z"', response.text)
            self.assertIn('/static/script.js', response.text)
            for control in ("search", "clear-search", "empty", "export"):
                self.assertIn(f'id="{control}"', response.text)
