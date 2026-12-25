from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from models import Models
from retrieval import ask, open_store
from store import Conflict, Store


class LiveRetrieval(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = Models()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"index.json"
        self.store = Store(self.path, self.models.embed, self.models.revision)

    def test_per_token_paraphrase(self):
        store = open_store(self.path, self.models)
        q = "How much KV memory does one token use?"
        result = ask(store, self.models, "operator", q)
        self.assertFalse(result["abstained"])
        self.assertIn("73,728", result["answer"])
        self.assertIn(result["answer"], result["hits"][0]["excerpt"])
        self.assertTrue(ask(store, self.models, "reader", q)["abstained"])

    def test_sentence_evidence_for_long_passage(self):
        store = open_store(self.path, self.models)
        q = "How much weight does the latest observation get?"
        result = ask(store, self.models, "operator", q)
        self.assertIn("25%", result["answer"])
        self.assertIn(result["answer"], result["hits"][0]["excerpt"])
        self.assertGreaterEqual(result["hits"][0]["sentence_vector"], .2)
        self.assertTrue(ask(store, self.models, "operator", "What is the GPU price per hour?")["abstained"])

    def test_first_import_is_atomic(self):
        embed = self.models.embed
        with patch.object(self.models, "embed", side_effect=[embed(["x"])*4, RuntimeError()]):
            with self.assertRaises(RuntimeError):
                open_store(self.path, self.models)
        self.assertFalse(self.path.exists())

    def test_access_filter_precedes_reranker_and_generation(self):
        store = open_store(self.path, self.models)
        q = "How much KV memory is retained per token?"
        with patch.object(self.models, "rank", wraps=self.models.rank) as rank:
            response = ask(store, self.models, "reader", q)
            self.assertTrue(response["abstained"])
            self.assertNotIn("73,728", str(rank.call_args_list))
            self.assertNotIn("scheduler", str(response["hits"]))
        result = ask(store, self.models, "operator", q)
        self.assertIn("73,728", result["answer"])
        self.assertIn(result["answer"], result["hits"][0]["excerpt"])

    def test_update_changes_answer_and_citation_together(self):
        for revision, days in enumerate((30, 14)):
            self.store.put("terms", "Returns", revision, "reader",
                           f"# Policy\nReturns are allowed for {days} days after purchase.")
            answer = ask(self.store, self.models, "reader", "How many days are returns allowed?")
            self.assertIn(f"{days} days", answer["answer"])
            self.assertEqual(answer["hits"][0]["version"], revision+1)
        self.store.delete("terms", 2)
        self.assertFalse(ask(self.store, self.models, "reader", "Returns?")["hits"])

    def test_conflicting_numbers_abstain(self):
        for days in (14, 30):
            self.store.put(str(days), "Returns", 0, "reader", f"Returns are allowed for {days} days.")
        result = ask(self.store, self.models, "reader", "How many days are returns allowed?")
        self.assertEqual(result["mode"], "Conflicting sources")

    def test_unverified_output_cannot_replace_source(self):
        store = open_store(self.path, self.models)
        with patch.object(self.models, "generate", return_value="unsubstantiated output"):
            result = ask(store, self.models, "reader", "How many tokens can a prompt contain?")
        self.assertIn("256 tokens", result["answer"])
        self.assertEqual(result["mode"], "Extractive fallback")

    def test_revocation_during_generation_discards_answer(self):
        store = open_store(self.path, self.models)
        def revoke(*args):
            store.delete("relay", 1)
            return "256 tokens"
        with patch.object(self.models, "generate", side_effect=revoke), self.assertRaises(Conflict):
            ask(store, self.models, "reader", "How many tokens can a prompt contain?")


class WindowTests(TestCase):
    def test_overlap_and_last_fragment(self):
        from compare import windows
        self.assertEqual(list(windows("a b c d e f", 4, 2)), ["a b c d", "c d e f"])
        self.assertEqual(list(windows("a b c", 2, 0)), ["a b", "c"])
        with self.assertRaises(ValueError):
            list(windows("a", 2, 2))
