from okf_context.indexing.lexical import normalize


FIELD_WEIGHTS = {"title": 4.0, "description": 3.0, "tags": 3.0, "heading": 2.0, "body": 1.0}


def score_fields(
    query: str,
    fields: dict[str, str],
    bm25_score: float = 0.0,
    query_terms: set[str] | None = None,
) -> tuple[float, list[str], dict[str, float]]:
    """Combine structured field boosts with an optional BM25 score."""
    terms = query_terms if query_terms is not None else set(normalize(query))
    matched: set[str] = set()
    breakdown: dict[str, float] = {}
    for name, text in fields.items():
        if not text:
            continue
        hits = terms.intersection(normalize(text))
        if hits:
            value = FIELD_WEIGHTS.get(name, 1.0) * len(hits)
            breakdown[name] = value
            matched.update(hits)
    if bm25_score > 0 and matched:
        breakdown["bm25"] = round(bm25_score, 6)
    return sum(breakdown.values()), sorted(matched), breakdown
