import tempfile
import unittest
from pathlib import Path

from okf_context import OKFContextConfig, OKFContextIndex, OKFRetriever


class RankingTests(unittest.TestCase):
    def test_title_and_tag_matches_rank(self):
        root = Path(__file__).parents[1] / "fixtures" / "okf"
        results = OKFRetriever(OKFContextIndex.build(OKFContextConfig(root)), OKFContextConfig(root)).search_context(query="authentication", limit=5)
        self.assertIn("services/auth", [result.concept_id for result in results])
        self.assertEqual(results, sorted(results, key=lambda item: (-item.score, item.concept_id)))
        self.assertIn("bm25", results[0].score_breakdown)
        self.assertGreater(results[0].score_breakdown["bm25"], 0)

    def test_bm25_breaks_ties_by_term_frequency_and_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "concise.md").write_text("---\ntitle: Guide\n---\n# Guide\n\ntoken token token\n", encoding="utf-8")
            (root / "noisy.md").write_text("---\ntitle: Guide\n---\n# Guide\n\ntoken " + " ".join(["filler"] * 40) + "\n", encoding="utf-8")
            config = OKFContextConfig(root)
            results = OKFRetriever(OKFContextIndex.build(config), config).search_context(query="token", limit=5)
            self.assertEqual([item.concept_id for item in results], ["concise", "noisy"])
