"""History persistence, privacy and deletion tests using synthetic files."""
import re
import sqlite3
from contextlib import closing
from io import BytesIO

from app import app
from test_support import DatabaseTestCase

LOG = b"2026-12-20T10:03:02Z ERROR demo worker[42]: private-marker\nbroken\n"


class HistoryTests(DatabaseTestCase):
    def upload(self, path="/", name="demo.log", **fields):
        return self.client.post(path, data={"file": (BytesIO(LOG), name), **fields})

    def records(self):
        response = self.client.get("/api/history")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json["error"])
        data = response.json["data"]
        self.assertEqual(data["count"], len(data["history"]))
        return data["history"]

    def token(self, html, field):
        return re.search(f'name="{field}" value="([^"]+)"', html)[1]

    def test_empty_sample_and_invalid_uploads(self):
        self.assertIn("No analyses yet", self.client.get("/history").text)
        for path in ("/", "/api/summary", "/api/logs"):
            self.assertEqual(self.client.get(path).status_code, 200)
        for path in ("/", "/api/analyze"):
            self.assertEqual(self.upload(path, "bad.csv").status_code, 400)
        self.assertEqual(self.records(), [])

    def test_both_sources_and_metadata_only(self):
        self.assertEqual(self.upload(name="a's <b>.log").status_code, 200)
        self.assertEqual(self.upload("/api/analyze", "second.txt").status_code, 200)
        records = self.records()
        self.assertEqual([r["filename"] for r in records], ["second.txt", "a's <b>.log"])
        row = records[0]
        self.assertRegex(row.pop("analyzed_at"), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(row, dict(id=2, filename="second.txt", total_entries=1,
                                   info_count=0, warning_count=0, error_count=1,
                                   debug_count=0, skipped_lines=1))
        with closing(sqlite3.connect(self.db_path)) as db:
            self.assertNotIn("private-marker", "\n".join(db.iterdump()))
        html = self.client.get("/history").text
        self.assertIn("&lt;b&gt;.log", html)
        self.assertEqual(html.count("<strong>2</strong>"), 4)

    def test_persisted_severity_counts(self):
        data = b"".join(LOG.splitlines(keepends=True)[0].replace(b"ERROR", level) * n
                        for n, level in enumerate((b"INFO", b"WARNING", b"ERROR", b"DEBUG"), 1))
        self.client.post("/", data={"file": (BytesIO(data), "levels.log")})
        row = self.records()[0]
        self.assertEqual(row["total_entries"], 10)
        self.assertEqual([row[level + "_count"] for level in ("info", "warning", "error", "debug")],
                         [1, 2, 3, 4])

    def test_refresh_and_intentional_reupload(self):
        token = self.token(self.client.get("/").text, "upload_id")
        first = self.upload(upload_id=token)
        self.assertEqual(first.status_code, 200)
        self.assertIn("No new history record", self.upload(upload_id=token).text)
        self.client.get("/")
        self.client.get("/history")
        self.assertEqual(len(self.records()), 1)
        self.upload(upload_id=self.token(first.text, "upload_id"))
        self.assertEqual(len(self.records()), 2)

    def test_delete_requires_post_and_correct_session(self):
        self.upload()
        self.upload("/api/analyze", "keep.log")
        token = self.token(self.client.get("/history").text, "csrf_token")
        url = "/history/1/delete"
        self.assertEqual(self.client.get(url).status_code, 405)
        for value in ("", "wrong", "é"):
            self.assertEqual(self.client.post(url, data={"csrf_token": value}).status_code, 403)
        other = app.test_client()
        other.get("/history")
        self.assertEqual(other.post(url, data={"csrf_token": token}).status_code, 403)
        self.assertEqual(len(self.records()), 2)
        response = self.client.post(url, data={"csrf_token": token})
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.location, "/history")
        self.assertEqual([r["filename"] for r in self.records()], ["keep.log"])
        self.assertEqual(self.client.post(url, data={"csrf_token": token}).status_code, 404)
