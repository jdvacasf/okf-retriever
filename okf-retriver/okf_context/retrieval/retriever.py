from okf_context.exceptions import ErrorCode, OKFError
from okf_context.retrieval.context_builder import build_context
from okf_context.retrieval.search import RetrievalService
from okf_context.retrieval.traversal import traverse


class OKFRetriever:
    def __init__(self, index, config):
        self.index, self.config = index, config
        self.service = RetrievalService(index, config)

    def search_context(self, **kwargs):
        return self.service.search_context(**kwargs)

    def search_sections(self, **kwargs):
        return self.service.search_sections(**kwargs)

    def browse(self, **kwargs):
        return self.service.browse(**kwargs)

    def inspect_concept(self, concept_id):
        return self.service.inspect(concept_id)


    def read_section(self, section_id):
        return self.service.read_section(section_id)

    def traverse_graph(self, **kwargs):
        requested_max_depth = kwargs.pop("max_depth", self.config.max_graph_depth)
        if not isinstance(requested_max_depth, int) or isinstance(requested_max_depth, bool) or requested_max_depth < 0:
            raise OKFError("invalid graph depth", ErrorCode.INVALID_GRAPH_DEPTH)
        max_depth = min(requested_max_depth, self.config.max_graph_depth)
        return traverse(self.index, max_depth=max_depth, **kwargs)

    def get_context(self, query, max_tokens=None, max_sections=8):
        return build_context(self.service, query, max_tokens or self.config.default_context_tokens, max_sections)
