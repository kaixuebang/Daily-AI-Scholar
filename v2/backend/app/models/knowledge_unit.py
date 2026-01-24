"""
Daily AI Scholar v2.0 - Knowledge Unit Model
Stores atomic knowledge points extracted from assets.
"""
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.database import Base

if TYPE_CHECKING:
    from app.models.asset import Asset


class KnowledgeUnit(Base):
    """
    KnowledgeUnit model for storing atomic knowledge points.
    
    Each knowledge unit represents a single concept, definition, or fact
    extracted from a source asset. Includes vector embedding for
    semantic similarity search.
    """

    __tablename__ = "knowledge_units"

    # ==========================================================================
    # Primary Key & Foreign Key
    # ==========================================================================
    id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid4()),
    )
    source_asset_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False),
        ForeignKey("assets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ==========================================================================
    # Knowledge Content
    # ==========================================================================
    concept_name: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        index=True,
    )
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[str | None] = mapped_column(Text, nullable=True)  # Original context
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)  # AI-generated summary

    # ==========================================================================
    # Source Location
    # ==========================================================================
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)  # Character offset
    end_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # ==========================================================================
    # Vector Embedding (pgvector)
    # ==========================================================================
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(settings.embedding_dimension),
        nullable=True,
    )

    # ==========================================================================
    # Scoring & Review
    # ==========================================================================
    importance_score: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False,
    )  # 0.0 - 1.0
    quality_score: Mapped[float] = mapped_column(
        Float,
        default=0.5,
        nullable=False,
    )  # 0.0 - 1.0
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # ==========================================================================
    # Timestamps
    # ==========================================================================
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # ==========================================================================
    # Relationships
    # ==========================================================================
    source_asset: Mapped["Asset"] = relationship(
        "Asset",
        back_populates="knowledge_units",
    )

    # ==========================================================================
    # Indexes
    # ==========================================================================
    __table_args__ = (
        # Create HNSW index for fast approximate nearest neighbor search
        Index(
            "ix_knowledge_units_embedding",
            embedding,
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    def __repr__(self) -> str:
        return f"<KnowledgeUnit(id={self.id}, concept={self.concept_name!r})>"

    @property
    def has_embedding(self) -> bool:
        """Check if embedding has been generated."""
        return self.embedding is not None

    @property
    def needs_review(self) -> bool:
        """Check if this unit needs review based on spaced repetition."""
        if self.last_reviewed_at is None:
            return True
        # Simple spaced repetition: review interval doubles each time
        days_since_review = (datetime.now(self.last_reviewed_at.tzinfo) - self.last_reviewed_at).days
        review_interval = min(2 ** self.review_count, 30)  # Max 30 days
        return days_since_review >= review_interval
