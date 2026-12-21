"""Synthetic upload tests. Run with python -m unittest."""
from io import BytesIO
import unittest

from app import MAX_FILE_SIZE, app

ENTRY = b"2026-12-20T08:00:01Z ERROR lab01 demo: <script>alert(1)</script>\n"


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def upload(self, data, name="demo.log"):
        response = self.client.post("/", data={"file": (BytesIO(data), name)})
        # Release the test client's multipart stream, including oversized requests.
        response.request.input_stream.close()
        return response

    def test_dashboard_and_reset(self):
        data = ENTRY + ENTRY.replace(b"ERROR", b"INFO")
        response = self.upload(data, "<example>.log")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn("&lt;example&gt;.log", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertNotIn("<script>alert", html)
        self.assertIn("Total entries <b>2</b>", html)
        self.assertEqual(html.count("<small>50.0%</small>"), 2)
        self.assertEqual(html.count('style="flex: 1"'), 2)
        self.assertEqual(html.count("<tr data-level="), 2)
        self.assertIn("Total entries <b>30</b>", self.client.get("/").text)

    def test_mixed_text(self):
        response = self.upload(b"\xef\xbb\xbf" + ENTRY + b"broken\n", "mixed.TXT")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Skipped 1 malformed", response.text)
        self.assertIn("Total entries <b>1</b>", response.text)

    def test_invalid_uploads(self):
        self.assertEqual(self.client.post("/").status_code, 400)
        for name, data, message in [
            ("empty.log", b"", "empty"),
            ("blank.txt", b" \n", "empty"),
            ("file.log.exe", ENTRY, "Unsupported"),
            ("../file.log", ENTRY, "Invalid filename"),
            (r"..\file.txt", ENTRY, "Invalid filename"),
            ("bad.log", ENTRY + b"\xff", "Invalid encoding"),
            ("binary.txt", ENTRY + b"\x00", "Invalid file content"),
            ("invalid.log", b"nonsense", "No valid entries"),
        ]:
            with self.subTest(name=name):
                response = self.upload(data, name)
                self.assertEqual(response.status_code, 400)
                self.assertIn(message, response.text)

    def test_size_limits(self):
        data = ENTRY.ljust(MAX_FILE_SIZE)
        self.assertEqual(self.upload(data).status_code, 200)
        for extra in (1, 65537):
            response = self.upload(data + b"x" * extra)
            self.assertEqual(response.status_code, 413)
            self.assertIn("5 MB", response.text)
