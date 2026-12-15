import re
from pathlib import PurePosixPath

from okf_context.config import OKFContextConfig
from okf_context.exceptions import ErrorCode, OKFError, OKFInvalidQuery
from okf_context.indexing.index import OKFContextIndex
from okf_context.indexing.lexical import normalize
from okf_context.models import SearchResult
from okf_context.parsing.frontmatter import freshness
from .ranking import score_fields

QUERY_TOKEN = re.compile(r"[\wÀ-ÿ]")


class RetrievalService:
    def __init__(self, index: OKFContextIndex, config: OKFContextConfig):
        if not index.ready:
            raise OKFError("index is not ready", ErrorCode.INDEX_NOT_READY)
        self.index, self.config = index, config

    def _validate_query(self, query: str) -> None:
        if not query or not query.strip() or not QUERY_TOKEN.search(query):
            raise OKFInvalidQuery("query has no searchable tokens")

    def _validate_lexical_indexes(self) -> None:
        if (self.index.concept_lexical is None or self.index.section_lexical is None
                or not self.index.concept_lexical.is_consistent(set(self.index.concepts))
                or not self.index.section_lexical.is_consistent(set(self.index.sections))):
            raise OKFError("lexical index is not ready", ErrorCode.LEXICAL_INDEX_NOT_READY)

    def _is_visible(self, concept) -> bool:
        if not self.config.include_drafts and concept.status == "draft":
            return False
        if not self.config.include_deprecated and concept.status == "deprecated":
            return False
        return True

    @staticmethod
    def _matches_path_prefix(path: str, prefix: str | None) -> bool:
        if not prefix:
            return True
        normalized = prefix.strip("/")
        if not normalized:
            return True
        return path == normalized or path.startswith(f"{normalized}/")

    def search_context(self, query: str, *, types=None, tags=None, status=None, path_prefix=None, limit=None) -> list[SearchResult]:
        self._validate_query(query)
        limit = self._limit(limit)
        self._validate_lexical_indexes()
        query_terms = set(normalize(query))
        candidates = self.index.concept_lexical.search(query, len(self.index.concepts))
        results = []
        for concept_id, bm25_score, _ in candidates:
            concept = self.index.concepts[concept_id]
            if not self._is_visible(concept):
                continue
            if types and concept.type not in types:
                continue
            if tags and not set(tags).intersection(concept.tags):
                continue
            if status and concept.status not in status:
                continue
            if not self._matches_path_prefix(concept.path, path_prefix):
                continue
            sections = [self.index.sections[item] for item in concept.section_ids]
            body = "\n".join(section.content for section in sections)
            score, matched, breakdown = score_fields(
                query,
                {"title": concept.title or "", "description": concept.description or "", "tags": " ".join(concept.tags), "body": body},
                bm25_score=bm25_score,
                query_terms=query_terms,
            )
            if concept.status == "current":
                breakdown["metadata"] = 0.1
                score += 0.1
            if score:
                results.append(SearchResult(concept.concept_id, concept.path, score, title=concept.title, matched_terms=matched, snippet=body[:self.config.snippet_chars], freshness=freshness(concept.stale_after), verified=concept.verified, status=concept.status, score_breakdown=breakdown))
        return sorted(results, key=lambda item: (-item.score, item.concept_id))[:limit]

    def search_sections(self, query: str, *, path_prefix=None, concept_ids=None, limit=None) -> list[SearchResult]:
        self._validate_query(query)
        limit = self._limit(limit)
        self._validate_lexical_indexes()
        query_terms = set(normalize(query))
        candidates = self.index.section_lexical.search(query, len(self.index.sections))
        results = []
        for section_id, bm25_score, _ in candidates:
            section = self.index.sections[section_id]
            concept = self.index.concepts[section.concept_id]
            if not self._is_visible(concept):
                continue
            if not self._matches_path_prefix(section.path, path_prefix):
                continue
            if concept_ids and section.concept_id not in concept_ids:
                continue
            score, matched, breakdown = score_fields(
                query,
                {"title": concept.title or "", "heading": " ".join(section.heading_path), "tags": " ".join(concept.tags), "body": section.content},
                bm25_score=bm25_score,
                query_terms=query_terms,
            )
            if score:
                results.append(SearchResult(concept.concept_id, section.path, score, section.section_id, concept.title, section.heading, matched, section.content[:self.config.snippet_chars], freshness(concept.stale_after), concept.verified, concept.status, breakdown))
        return sorted(results, key=lambda item: (-item.score, item.section_id or ""))[:limit]

    def browse(self, path: str = "", depth: int = 1) -> dict:
        if depth < 1:
            raise OKFError("invalid depth", ErrorCode.INVALID_LIMIT)
        prefix = path.strip("/")
        concepts = []
        directories: set[str] = set()
        for concept in sorted(self.index.concepts.values(), key=lambda item: item.concept_id):
            if not self._is_visible(concept):
                continue
            if prefix:
                if concept.path == prefix:
                    rel_path = ""
                elif concept.path.startswith(f"{prefix}/"):
                    rel_path = concept.path[len(prefix) + 1:]
                else:
                    continue
            else:
                rel_path = concept.path
            rel_parts = PurePosixPath(rel_path).parts if rel_path else ()
            if len(rel_parts) <= depth:
                concepts.append({"concept_id": concept.concept_id, "title": concept.title, "type": concept.type})
            if len(rel_parts) > 1:
                for level in range(1, min(depth, len(rel_parts) - 1) + 1):
                    sub = "/".join(rel_parts[:level])
                    directories.add(f"{prefix}/{sub}" if prefix else sub)
        return {"path": path, "concepts": concepts, "directories": sorted(directories), "depth": depth}

    def inspect(self, concept_id: str):
        return self.index.get_concept(concept_id)

    def read_section(self, section_id: str):
        return self.index.get_section(section_id)

    def _limit(self, limit: int | None) -> int:
        value = self.config.default_search_limit if limit is None else limit
        if value < 1 or value > self.config.max_search_limit:
            raise OKFError("invalid limit", ErrorCode.INVALID_LIMIT)
        return value
