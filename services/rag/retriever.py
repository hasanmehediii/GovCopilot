import asyncio
import math
import re
import unicodedata
from collections import Counter

import httpx
from pgvector.sqlalchemy import Vector
from sqlalchemy import func, literal_column, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.contracts import Evidence, SearchResult
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.rag.embeddings import embed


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


def retrieve(query: str, top_k: int, document_id: str | None, vector) -> list[Evidence]:
    engine = get_engine()
    with Session(engine) as session:
        base = select(Chunk, Document).join(Document, Chunk.document_id == Document.id)
        if document_id:
            base = base.where(Document.id == document_id)
        if engine.dialect.name == "postgresql":
            # Build search tsquery using PostgreSQL's 'simple' parser
            # so decimals (5.2), dates (01.02.2020), URLs, etc. match indexed lexemes
            ts_query_str = session.scalar(
                select(
                    func.array_to_string(
                        func.tsvector_to_array(
                            func.to_tsvector(literal_column("'simple'"), query)
                        ),
                        " | ",
                    )
                )
            )
            lexical = []
            if ts_query_str:
                search_query = func.to_tsquery(literal_column("'simple'"), ts_query_str)
                document_vector = func.to_tsvector(literal_column("'simple'"), Chunk.text)
                rank = func.ts_rank_cd(document_vector, search_query)
                lexical = list(
                    session.execute(
                        base.where(document_vector.bool_op("@@")(search_query))
                        .order_by(rank.desc(), Chunk.id)
                        .limit(30)
                    )
                )
            dense = []
            if vector is not None:
                distance = Chunk.embedding.cast(Vector(1024)).cosine_distance(vector)
                dense = list(
                    session.execute(
                        base.where(Chunk.embedding.is_not(None))
                        .where(Document.embedding_model == get_settings().embedding_model)
                        .where(distance < 0.75)
                        .order_by(distance)
                        .limit(30)
                    )
                )
        else:
            # Small-corpus development fallback; PostgreSQL uses indexed full-text/vector queries.
            rows = list(session.execute(base))
            terms = Counter(tokens(query))
            ranked = [(sum((terms & Counter(tokens(c.text))).values()), c, d) for c, d in rows]
            ranked.sort(key=lambda row: row[0], reverse=True)
            lexical = [(c, d) for score, c, d in ranked[:30] if score > 0]
            dense = []
            if vector is not None:
                scores = [
                    (cosine(vector, c.embedding), c, d)
                    for c, d in rows
                    if c.embedding is not None
                    and d.embedding_model == get_settings().embedding_model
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
                    )
                fused[chunk.id].score += 1 / (60 + rank)
                fused[chunk.id].retrieval_methods.append(method)
        return sorted(fused.values(), key=lambda item: item.score, reverse=True)[:top_k]


async def hybrid_search(query: str, top_k: int = 5, document_id: str | None = None) -> SearchResult:
    if not query.strip() or len(query) > 4000 or not 1 <= top_k <= 10:
        raise ValueError("Query must be 1-4000 characters and top_k between 1 and 10.")
    warnings = []
    vector = None
    if get_settings().enable_embeddings:
        try:
            vector = (await embed([query]))[0]
        except (httpx.HTTPError, ValueError, KeyError):
            warnings.append("Embeddings unavailable; using lexical retrieval.")
    evidence = await asyncio.to_thread(retrieve, query, top_k, document_id, vector)
    return SearchResult(
        evidence=evidence, mode="hybrid" if vector else "lexical", warnings=warnings
    )
