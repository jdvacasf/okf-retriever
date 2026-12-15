import tempfile
import unittest
from pathlib import Path

from okf_context import OKFContextConfig, OKFContextIndex, OKFRetriever
from okf_context.exceptions import ErrorCode, OKFError
from okf_context.tools import create_okf_tools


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
        self.assertEqual(retriever.search_context(query="auth", path_prefix="serv"), [])
        self.assertEqual(retriever.search_sections(query="auth", path_prefix="serv"), [])
        self.assertTrue(retriever.search_context(query="auth", path_prefix="services"))
        self.assertTrue(retriever.search_sections(query="auth", path_prefix="services"))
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
        with self.assertRaises(OKFError):
            retriever.traverse_graph(concept_id="services/auth", depth=2, max_depth=5)
        self.assertIsInstance(retriever.traverse_graph(concept_id="services/auth", max_depth=1), list)

        zero_config = OKFContextConfig(root, max_graph_depth=0)
        zero_depth = OKFRetriever(retriever.index, zero_config)
        self.assertEqual(zero_depth.traverse_graph(concept_id="services/auth"), [])
        self.assertEqual(create_okf_tools(zero_depth)["traverse_okf_graph"](concept_id="services/auth"), [])
