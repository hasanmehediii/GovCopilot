"""Optional cross-encoder reranking; install the ml extra before enabling."""

from functools import lru_cache

from services.common.contracts import Evidence


@lru_cache
def _model():
    from sentence_transformers import CrossEncoder

    return CrossEncoder("BAAI/bge-reranker-v2-m3")


def rerank(query: str, evidence: list[Evidence]) -> list[Evidence]:
    if not evidence:
        return []
    scores = _model().predict([(query, item.text) for item in evidence])
    return [
        item for _, item in sorted(zip(scores, evidence), key=lambda pair: pair[0], reverse=True)
    ]
