import asyncio
import math
import re
import unicodedata
from collections import Counter

import httpx
from pgvector.sqlalchemy import Vector
from sqlalchemy import case, func, literal_column, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.contracts import Evidence, SearchResult
from services.common.database import get_engine
from services.common.models import Chunk, ChunkVector, Document
from services.rag.diagnostics import LocalInferenceBusy, unique_codes
from services.rag.embeddings import embed
from services.rag.guardrails import STOP_WORDS
from services.rag.indexes import active_index, compatible_index
from services.rag.provenance import RETRIEVAL_VERSION
from services.rag.reranker import rerank

RRF_K = 60


def tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFC", text).lower()
    base_parts = [part for part in re.split(r"[^\w\u0980-\u09ff.]+", normalized) if part]
    result = []
    for part in base_parts:
        part = part.strip(".")
        if not part:
            continue
        result.append(part)
        if "." in part:
            result.extend([p for p in part.split(".") if p])
    return result


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    denominator = math.sqrt(sum(x * x for x in a) * sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / denominator if denominator else 0.0


def bengali_terms(text: str) -> set[str]:
    """Normalize common inflections while retaining the original evidence for citation."""
    terms = set()
    for word in tokens(text):
        if word in STOP_WORDS or not re.fullmatch(r"[\u0980-\u09ff]+", word):
            continue
        for suffix in ("গুলোর", "গুলো", "দের", "ত্ব", "ের", "কে", "তে", "র", "ে"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word.removesuffix(suffix)
                break
        terms.add(word)
    return terms


def _rank_bengali(rows, query_terms):
    # Rank distinct query concepts, discounting those shared by most candidates.
    matches = [
        (bengali_terms(c.text) & query_terms, bengali_terms(d.title) & query_terms) for c, d in rows
    ]
    counts = Counter(term for body, title in matches for term in body | title)
    weights = {term: math.log1p(len(rows) / count) for term, count in counts.items()}
    scores = [
        math.fsum(weights[t] for t in body) + math.fsum(weights[t] for t in title)
        for body, title in matches
    ]
    return [row for score, row in sorted(zip(scores, rows), key=lambda pair: -pair[0]) if score]


def retrieve(
    query: str,
    top_k: int,
    document_id: str | None,
    vector,
    *,
    index_id: str | None = None,
    dimensions: int = 1024,
    document_ids: frozenset | None = None,
) -> list[Evidence]:
    if document_ids is not None and (
        not document_ids or (document_id and document_id not in document_ids)
    ):
        return []  # Nothing the caller may read: no query, no evidence.
    engine = get_engine()
    with Session(engine) as session:
        base = select(Chunk, Document).join(Document, Chunk.document_id == Document.id)
        if document_id:
            base = base.where(Document.id == document_id)
        if document_ids is not None:
            base = base.where(Document.id.in_(sorted(document_ids)))
        # Keep the exact lexical ranking for mixed identifiers, dates and clause numbers.
        bn_terms = set() if re.search(r"[a-zA-Z\d]", query) else bengali_terms(query)
        if engine.dialect.name == "postgresql":
            # Build search tsquery using PostgreSQL's 'simple' parser
            # so decimals (5.2), dates (01.02.2020), URLs, etc. match indexed lexemes
            ts_query_str = session.scalar(
                select(
                    func.array_to_string(
                        func.tsvector_to_array(func.to_tsvector(literal_column("'simple'"), query)),
                        " | ",
                    )
                )
            )
            lexical = []
            if ts_query_str:
                if bn_terms:
                    # The simple dictionary indexes Bengali inflections as different words.
                    ts_query_str += " | " + " | ".join(f"'{t}':*" for t in sorted(bn_terms))
                search_query = func.to_tsquery(literal_column("'simple'"), ts_query_str)
                document_vector = func.to_tsvector(literal_column("'simple'"), Chunk.text)
                rank = func.ts_rank_cd(document_vector, search_query)
                lexical = list(
                    session.execute(
                        base.where(document_vector.bool_op("@@")(search_query))
                        .order_by(rank.desc(), Chunk.id)
                        .limit(120 if bn_terms else 30)
                    )
                )
                if bn_terms:
                    lexical = _rank_bengali(lexical, bn_terms)[:30] or lexical[:30]
            dense = []
            if vector is not None:
                dense_base = base
                if index_id:
                    dense_base = dense_base.join(ChunkVector, ChunkVector.chunk_id == Chunk.id)
                    # CASE protects dimension casts when the planner reorders predicates.
                    selected_vector = case(
                        (ChunkVector.index_id == index_id, ChunkVector.embedding), else_=None
                    )
                    distance = selected_vector.cast(Vector(dimensions)).cosine_distance(vector)
                    dense_base = dense_base.where(ChunkVector.index_id == index_id)
                else:
                    distance = Chunk.embedding.cast(Vector(1024)).cosine_distance(vector)
                    dense_base = dense_base.where(Chunk.embedding.is_not(None)).where(
                        Document.embedding_model == get_settings().embedding_model
                    )
                dense = list(
                    session.execute(dense_base.where(distance < 0.75).order_by(distance).limit(30))
                )
        else:
            # Small-corpus development fallback; PostgreSQL uses indexed full-text/vector queries.
            rows = list(session.execute(base))
            terms = Counter(tokens(query))
            ranked = [(sum((terms & Counter(tokens(c.text))).values()), c, d) for c, d in rows]
            ranked.sort(key=lambda row: row[0], reverse=True)
            lexical = [(c, d) for score, c, d in ranked[:30] if score > 0]
            if bn_terms:
                lexical = _rank_bengali(rows, bn_terms)[:30] or lexical
            dense = []
            if vector is not None:
                selected_vectors = (
                    dict(
                        session.execute(
                            select(ChunkVector.chunk_id, ChunkVector.embedding).where(
                                ChunkVector.index_id == index_id
                            )
                        ).all()
                    )
                    if index_id
                    else {}
                )
                scores = [
                    (cosine(vector, selected_vectors[c.id] if index_id else c.embedding), c, d)
                    for c, d in rows
                    if (
                        c.id in selected_vectors
                        if index_id
                        else (
                            c.embedding is not None
                            and d.embedding_model == get_settings().embedding_model
                        )
                    )
                ]
                scores.sort(key=lambda row: row[0], reverse=True)
                dense = [(c, d) for score, c, d in scores[:30] if score > 0.25]

        fused: dict[str, Evidence] = {}
        for method, rows in [("lexical", lexical), ("dense", dense)]:
            for rank, (chunk, doc) in enumerate(rows, 1):
                if chunk.id not in fused:
                    fused[chunk.id] = Evidence(
                        chunk_id=chunk.id,
                        document_id=doc.id,
                        title=doc.title,
                        agency=doc.agency,
                        page=chunk.page,
                        text=chunk.text,
                        official_url=doc.official_url,
                        score=0,
                        retrieval_methods=[],
                        pdf_sha256=doc.sha256,
                        reviewed_text_sha256=doc.text_sha256,
                    )
                fused[chunk.id].score += 1 / (RRF_K + rank)
                fused[chunk.id].retrieval_methods.append(method)
        return sorted(fused.values(), key=lambda item: item.score, reverse=True)[:top_k]


def first_stage_agrees(evidence: list[Evidence]) -> bool:
    """Lexical and dense search both ranked the top passage first (its RRF score is 2/61)."""
    if not evidence:
        return False
    top = evidence[0]
    return {"lexical", "dense"} <= set(top.retrieval_methods) and math.isclose(
        top.score, 2 / (RRF_K + 1)
    )


async def hybrid_search(
    query: str,
    top_k: int = 5,
    document_id: str | None = None,
    *,
    document_ids: frozenset | None = None,
) -> SearchResult:
    if not query.strip() or len(query) > 4000 or not 1 <= top_k <= 10:
        raise ValueError("Query must be 1-4000 characters and top_k between 1 and 10.")
    warnings = []
    diagnostics = []
    settings = get_settings()
    versions = {"retrieval": RETRIEVAL_VERSION}
    index = None
    vector = None
    if settings.enable_embeddings:
        try:
            index = await asyncio.to_thread(active_index)
            if not index:
                vector = None
                diagnostics.append("embedding_index_unavailable")
            elif not compatible_index(index):
                vector = None
                diagnostics.append("embedding_index_mismatch")
            else:
                vector = (await embed([query]))[0]
                versions.update(embedding_index=index["id"], corpus_sha256=index["corpus_sha256"])
        except (TimeoutError, httpx.TimeoutException):
            diagnostics.append("embedding_timeout")
            warnings.append("Embeddings unavailable; using lexical retrieval.")
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            TypeError,
            ImportError,
            OSError,
            LocalInferenceBusy,
        ):
            diagnostics.append("embedding_unavailable")
            warnings.append("Embeddings unavailable; using lexical retrieval.")
        if diagnostics and not warnings:
            warnings.append("Embeddings unavailable; using lexical retrieval.")
    count = settings.retrieval_candidate_k if settings.enable_reranker else top_k
    kwargs = {"index_id": index["id"], "dimensions": index["dimensions"]} if vector else {}
    evidence = await asyncio.to_thread(
        retrieve, query, count, document_id, vector, document_ids=document_ids, **kwargs
    )
    selective = settings.reranker_policy == "selective"
    if settings.enable_reranker and selective:
        versions["reranker_policy"] = "selective"
    if settings.enable_reranker and evidence and selective and first_stage_agrees(evidence):
        # Not "reranker_": that prefix means the reranker failed (see the warning below).
        diagnostics.append("rerank_skipped_agreement")
    elif settings.enable_reranker and evidence:
        try:
            # A failed or timed-out worker must not mutate the evidence used by generation.
            candidates = [item.model_copy(deep=True) for item in evidence]
            original = {item.chunk_id: item for item in evidence}
            ranked = await asyncio.wait_for(
                asyncio.to_thread(rerank, query, candidates),
                timeout=settings.reranker_timeout_seconds,
            )
            if len(ranked) != len(evidence) or {item.chunk_id for item in ranked} != set(original):
                raise ValueError("Reranker changed the candidate set")
            if any(item != original[item.chunk_id] for item in ranked):
                raise ValueError("Reranker changed evidence")
            evidence = ranked
            versions["reranker"] = settings.reranker_model + "@" + settings.reranker_revision
        except TimeoutError:
            diagnostics.append("reranker_timeout")
        except Exception:
            diagnostics.append("reranker_unavailable")
        if any(code.startswith("reranker_") for code in diagnostics):
            warnings.append("Reranker unavailable; preserving retrieval ranking.")
    evidence = evidence[:top_k]
    if evidence:
        # passages/editions reuse this module's tokenizers, so import them here.
        from services.rag.editions import UNRESOLVED_WARNING, annotate, edition_map

        try:
            relations, map_sha256 = edition_map(settings.edition_map_file)
            if map_sha256:
                versions["edition_map_sha256"] = map_sha256
        except (OSError, UnicodeDecodeError, ValueError):
            relations = ()
            diagnostics.append("edition_map_unavailable")
            warnings.append("Amendment links unavailable; passages are shown without them.")
        try:
            # Annotation only adds fields; a failure must leave the ranked evidence intact.
            evidence, codes = await asyncio.to_thread(
                annotate,
                query,
                [item.model_copy(deep=True) for item in evidence],
                top_k,
                relations,
                document_ids=document_ids,
                # A search confined to one document links, but does not return, the other.
                include_partners=document_id is None,
            )
            diagnostics.extend(codes)
            if "edition_unresolved" in codes:
                warnings.append(UNRESOLVED_WARNING)
        except Exception:
            diagnostics.append("evidence_annotation_failed")
    return SearchResult(
        evidence=evidence,
        mode="hybrid" if vector else "lexical",
        warnings=warnings,
        diagnostic_codes=unique_codes(diagnostics),
        versions=versions,
    )
