import tempfile
import unittest
from pathlib import Path

from okf_context import OKFContextConfig, OKFContextIndex, OKFRetriever


class ContextBuilderTests(unittest.TestCase):
    def test_context_has_provenance_and_budget(self):
        root = Path(__file__).parents[1] / "fixtures" / "okf"
        config = OKFContextConfig(root, default_context_tokens=20)
        package = OKFRetriever(OKFContextIndex.build(config), config).get_context("authentication", max_tokens=20)
        self.assertLessEqual(package.estimated_tokens, 20)
        self.assertTrue(all(section.path for section in package.sections))

    def test_graph_expansion_preserves_freshness(self):
        root = Path(__file__).parents[1] / "fixtures" / "okf"
        config = OKFContextConfig(root)
        package = OKFRetriever(OKFContextIndex.build(config), config).get_context("redis", max_tokens=100)
        self.assertTrue(any(section.freshness != "unknown" for section in package.sections))

    def test_context_builder_prioritizes_relevant_neighbor_sections_and_respects_zero_depth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "seed.md").write_text("---\ntitle: Seed\n---\n# Gateway\n\nConfigure gateway with [Target](target.md).\n", encoding="utf-8")
            (root / "target.md").write_text(
                "---\ntitle: Target\n---\n# Unrelated\n\nGeneral overview.\n\n# Rate Limiting\n\nAPI rate limiting policy.\n",
                encoding="utf-8",
            )
            config = OKFContextConfig(root, default_search_limit=1, max_search_limit=1, max_graph_depth=1)
            retriever = OKFRetriever(OKFContextIndex.build(config), config)
            package = retriever.get_context("gateway policy", max_sections=2)
            self.assertEqual([item.section_id for item in package.sections], ["seed#gateway", "target#rate-limiting"])

            zero_depth = OKFRetriever(retriever.index, OKFContextConfig(root, max_graph_depth=0))
            no_neighbors = zero_depth.get_context("gateway", max_sections=4)
            self.assertEqual([item.concept_id for item in no_neighbors.sections], ["seed"])
