import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from store import Conflict, Store, mask


class StoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "library.json"
        self.calls = []
        self.store = Store(self.path, self.embed, "local")

    def embed(self, texts):
        self.calls.extend(texts)
        return [[0.5] * 384 for _ in texts]

    def write(self, text, version=0, access="reader"):
        return self.store.put("manual", "Manual", version, access, text)

    def test_mask_before_persistence_and_embedding(self):
        source = "# Contact\r\nＭary@\nexample.org\nAPI_KEY=abc123\nCall +1 (202) 555-0112"
        doc = self.write(source)
        self.assertEqual(doc["masked"], 3)
        for private in ("Mary", "example.org", "abc123", "555"):
            self.assertNotIn(private, self.path.read_text() + str(self.calls))
        self.assertEqual(self.store.chunks("reader")[-1]["start"], 4)
        for text in ("At 72 req/s the p95 was 492 ms.", "2026-12-22 11:02", "3.1415926535897"):
            self.assertEqual(mask(text), text)

    def test_repeat_and_repagination(self):
        source = "# Terms\nWindow is 30 days.\n\n## Returns\nAttach a receipt."
        original = self.write(source)
        self.assertEqual(original, self.write(source))
        self.assertEqual(len(self.calls), 2)
        doc = self.write("Policy\f" + source.replace("30", "14"), 1)
        self.assertEqual(doc["reused"], 1)
        self.assertEqual(len(self.calls), 4)
        parts = self.store.chunks("reader")
        self.assertEqual([p["page"] for p in parts], [1, 2, 2])
        self.assertEqual({p["version"] for p in parts}, {2})
        self.assertNotIn("30 days", self.path.read_text())
        for p in parts:
            lines = doc["text"].split("\n")
            self.assertEqual("\n".join(lines[p["start"]-1:p["end"]]), p["excerpt"])

    def test_role_change_without_reembedding_and_delete_survives_restart(self):
        self.write("Restricted document")
        self.write("Restricted document", 1, "operator")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.store.library("reader"), [])
        self.assertEqual(self.store.chunks("reader"), [])
        self.assertEqual(len(self.store.chunks("operator")), 1)
        with self.assertRaises(ValueError):
            self.store.library("admin")
        with self.assertRaises(Conflict):
            self.store.delete("manual", 1)
        self.store.delete("manual", 2)
        self.assertNotIn("Restricted", self.path.read_text())
        self.assertNotIn("embedding", self.path.read_text())
        self.assertEqual(Store(self.path, self.embed, "local").library("operator"), [])
        with self.assertRaises(Conflict):
            self.write("Restricted document")

    def test_failed_staging_and_write_do_not_replace_live_version(self):
        doc = self.write("Original text")
        for vectors in ([], [[float("nan")] * 384], [[1.0]]):
            with patch.object(self.store, "embed", return_value=vectors), self.assertRaises(RuntimeError):
                self.write("Changed", 1)
        with patch("store.os.replace", side_effect=OSError), self.assertRaises(OSError):
            self.write("Changed", 1)
        self.assertEqual(self.store.library("reader"), [doc])
        self.assertEqual(Store(self.path, self.embed, "local").library("reader"), [doc])
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.assertEqual(self.write("Changed", 1)["version"], 2)
        self.assertEqual(len(self.store.chunks("reader")), 1)

    def test_late_publish_cannot_restore_revoked_access(self):
        self.write("Original text")
        def delayed(batch):
            self.write("Original text", 1, "operator")
            return self.embed(batch)

        with patch.object(self.store, "embed", delayed), self.assertRaises(Conflict):
            self.write("Late", 1)
        self.assertEqual(self.store.chunks("reader"), [])
        self.assertEqual(self.store.chunks("operator")[0]["excerpt"], "Original text")

    def test_tables_repeat_header_in_embeddings_without_changing_lines(self):
        table = "| Plan | Delay |\n| --- | --- |\n" + "| Basic | 30 ms |\n" * 60
        self.write(table)
        parts = self.store.chunks("reader")
        self.assertEqual(len(parts), 2)
        self.assertIn("| Plan | Delay |", self.calls[-1])
        self.assertNotIn("Delay", parts[-1]["excerpt"])
        self.assertEqual(parts[-1]["end"], 62)
        self.assertTrue(all(len(p["excerpt"]) <= 750 for p in parts))

    def test_invalid_requests_have_no_side_effect(self):
        for source in ("# Title only", "  ", "x" * 50001, None):
            with self.assertRaises(ValueError):
                self.write(source)
        with self.assertRaises(ValueError):
            self.write("Document", False)
        self.assertFalse(self.path.exists())
        self.assertFalse(self.calls)
