from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[str] = mapped_column(Text)
    agency: Mapped[str] = mapped_column(Text)
    official_url: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    local_filename: Mapped[str] = mapped_column(Text)
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    # SHA-256 of the reviewed text artifact the chunks came from; None for native PDF text.
    text_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(
        JSON().with_variant(Vector(1024), "postgresql"), nullable=True
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[str] = mapped_column(String(40))
    action: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON)
    previous_hash: Mapped[str] = mapped_column(String(64))
    event_hash: Mapped[str] = mapped_column(String(64))


class AcquisitionJob(Base):
    __tablename__ = "acquisition_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    active_key: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    kind: Mapped[str] = mapped_column(String(16))
    site: Mapped[str] = mapped_column(String(16))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), index=True)
    stage: Mapped[str] = mapped_column(String(40))
    attempts: Mapped[int] = mapped_column(Integer)
    max_attempts: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[float] = mapped_column(Float, index=True)
    updated_at: Mapped[float] = mapped_column(Float)
    run_after: Mapped[float] = mapped_column(Float, index=True)
    started_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    finished_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class AcquisitionRequestKey(Base):
    __tablename__ = "acquisition_request_keys"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    job_id: Mapped[str] = mapped_column(ForeignKey("acquisition_jobs.id"), index=True)


class RetrievalIndex(Base):
    __tablename__ = "retrieval_indexes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(Text)
    revision: Mapped[str] = mapped_column(Text)
    backend: Mapped[str] = mapped_column(String(32))
    parameters_sha256: Mapped[str] = mapped_column(String(64))
    dimensions: Mapped[int] = mapped_column(Integer)
    corpus_sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[str] = mapped_column(String(40))


class ChunkVector(Base):
    __tablename__ = "chunk_vectors"

    index_id: Mapped[str] = mapped_column(
        ForeignKey("retrieval_indexes.id", ondelete="CASCADE"), primary_key=True
    )
    chunk_id: Mapped[str] = mapped_column(
        ForeignKey("chunks.id", ondelete="CASCADE"), primary_key=True
    )
    # Separate versioned spaces may have different dimensions. Cast to the
    # selected dimension only after restricting to a single index at query time.
    embedding: Mapped[list[float]] = mapped_column(JSON().with_variant(Vector(), "postgresql"))


class RetrievalSelection(Base):
    __tablename__ = "retrieval_selection"

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    index_id: Mapped[str | None] = mapped_column(ForeignKey("retrieval_indexes.id"))


# Identity and access (docs/guideline/access-contract.md). Times are UNIX seconds.
class Office(Base):
    __tablename__ = "offices"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(Text)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True)
    display_name: Mapped[str] = mapped_column(Text)
    office_id: Mapped[str] = mapped_column(ForeignKey("offices.id"), index=True)
    password_hash: Mapped[str] = mapped_column(Text)
    created_at: Mapped[float] = mapped_column(Float)
    disabled_at: Mapped[float | None] = mapped_column(Float, nullable=True)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(32), primary_key=True)


class UserSession(Base):
    __tablename__ = "sessions"

    # Only the SHA-256 of the cookie token is stored.
    token_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[float] = mapped_column(Float)
    last_seen_at: Mapped[float] = mapped_column(Float)
    expires_at: Mapped[float] = mapped_column(Float)
    revoked_at: Mapped[float | None] = mapped_column(Float, nullable=True)


class DocumentAccess(Base):
    __tablename__ = "document_access"

    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    classification: Mapped[str] = mapped_column(String(16))
    updated_by: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[float] = mapped_column(Float)


class DocumentGrant(Base):
    __tablename__ = "document_grants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    office_id: Mapped[str | None] = mapped_column(ForeignKey("offices.id"), nullable=True)
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    granted_by: Mapped[str] = mapped_column(String(64))
    granted_at: Mapped[float] = mapped_column(Float)
    revoked_at: Mapped[float | None] = mapped_column(Float, nullable=True)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username_sha256: Mapped[str] = mapped_column(String(64), index=True)
    attempted_at: Mapped[float] = mapped_column(Float, index=True)


class RegisteredSource(Base):
    """A publisher the collector may read (access contract and WORK_ALLOCATION item 1)."""

    __tablename__ = "registered_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    publisher: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(24))
    host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    entry_pages: Mapped[list] = mapped_column(JSON)
    attachment_rules: Mapped[list] = mapped_column(JSON)
    document_types: Mapped[list] = mapped_column(JSON)
    relevance: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    updated_by: Mapped[str] = mapped_column(String(64))
    updated_at: Mapped[float] = mapped_column(Float)


class DocumentVersion(Base):
    """One edition of a work: immutable PDF bytes plus provenance (WORK_ALLOCATION item 2)."""

    __tablename__ = "document_versions"

    document_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    source: Mapped[str] = mapped_column(String(64))
    publisher: Mapped[str] = mapped_column(Text)
    issuer: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    final_url: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    source_page_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    retrieved_at: Mapped[float] = mapped_column(Float)
    byte_size: Mapped[int] = mapped_column(Integer)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    object_path: Mapped[str] = mapped_column(Text)
    text_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    supplied_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    supplied_at: Mapped[float | None] = mapped_column(Float, nullable=True)
    permitted_use: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(64))
    reviewed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reviewed_at: Mapped[float | None] = mapped_column(Float, nullable=True)


class SectionExplanation(Base):
    """A Simplify result for one section text; reviewed rows are served before generating."""

    __tablename__ = "section_explanations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(String(128))
    version_sha256: Mapped[str] = mapped_column(String(64))
    section_key: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(8))
    # Digest of the exact section text explained: any re-extraction makes a new key.
    source_sha256: Mapped[str] = mapped_column(String(64))
    revision: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16))
    statements: Mapped[list] = mapped_column(JSON)
    generator_sha256: Mapped[str] = mapped_column(String(64))
    created_by: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[float] = mapped_column(Float)
    reviewed_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reviewed_at: Mapped[float | None] = mapped_column(Float, nullable=True)
