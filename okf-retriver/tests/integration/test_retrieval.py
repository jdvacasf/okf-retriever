import tempfile
import unittest
from pathlib import Path

from okf_context import OKFContextConfig, OKFContextIndex, OKFRetriever
from okf_context.exceptions import ErrorCode, OKFError


class RetrievalHardeningTests(unittest.TestCase):
    def test_retrieval_is_deterministic_and_lexical_indexes_ready(self):
        root = Path(__file__).parents[1] / "fixtures" / "okf"
        config = OKFContextConfig(root)
        first = OKFRetriever(OKFContextIndex.build(config), config).search_context(query="authentication")
        second = OKFRetriever(OKFContextIndex.build(config), config).search_context(query="authentication")
        self.assertEqual(first, second)

    def test_config_filters_drafts_and_deprecated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "active.md").write_text("---\ntitle: Active Auth\nstatus: current\n---\n# Active\n\nauth flow\n", encoding="utf-8")
            (root / "draft.md").write_text("---\ntitle: Draft Auth\nstatus: draft\n---\n# Draft\n\nauth flow\n", encoding="utf-8")
            (root / "old.md").write_text("---\ntitle: Old Auth\nstatus: deprecated\n---\n# Old\n\nauth flow\n", encoding="utf-8")

            index = OKFContextIndex.build(OKFContextConfig(root))
            filtered = OKFRetriever(index, OKFContextConfig(root, include_drafts=False, include_deprecated=False))
            self.assertEqual([item.concept_id for item in filtered.search_context(query="auth")], ["active"])
            self.assertEqual([item.concept_id for item in filtered.search_sections(query="auth")], ["active"])
            self.assertEqual([item["concept_id"] for item in filtered.browse()["concepts"]], ["active"])

    def test_browse_respects_path_boundaries_and_depth(self):
        root = Path(__file__).parents[1] / "fixtures" / "okf"
        config = OKFContextConfig(root)
        retriever = OKFRetriever(OKFContextIndex.build(config), config)

        self.assertEqual(retriever.browse(path="serv")["concepts"], [])
        shallow = retriever.browse(path="", depth=1)
        self.assertTrue(all("/" not in item["concept_id"] for item in shallow["concepts"]))
        self.assertIn("services", shallow["directories"])
        deep = retriever.browse(path="", depth=2)
        self.assertTrue(any(item["concept_id"] == "services/auth" for item in deep["concepts"]))

    def test_traverse_graph_respects_configured_max_depth(self):
        root = Path(__file__).parents[1] / "fixtures" / "okf"
        config = OKFContextConfig(root, max_graph_depth=1)
        retriever = OKFRetriever(OKFContextIndex.build(config), config)
        with self.assertRaises(OKFError) as raised:
            retriever.traverse_graph(concept_id="services/auth", depth=2)
        self.assertEqual(raised.exception.code, ErrorCode.INVALID_GRAPH_DEPTH)
