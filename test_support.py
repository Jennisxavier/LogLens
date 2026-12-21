"""Give each Flask test a private database, removed even if a test fails."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from app import app


class DatabaseTestCase(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db_path = Path(directory.name) / "test.sqlite3"
        config = patch.dict(app.config, DATABASE=self.db_path, TESTING=True)
        config.start()
        self.addCleanup(config.stop)
        self.client = app.test_client()
